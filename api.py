from pathlib import Path
import tempfile
from time import perf_counter
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from pydantic import BaseModel, Field, ValidationError

from agente import PRODUCTOS, consultar, catalogo, link_pdf
from evidencia import Evidencia
from fichas_tecnicas import FichaComparable, OpcionFicha, ficha_comparable
from resumen_tecnico import SolicitudResumen, generar_pdf
from transcribir import transcribir
from fastapi.staticfiles import StaticFiles

app = FastAPI(
    title="Agente de Fichas Técnicas",
    description="Consulta fichas técnicas de productos cárnicos y del mar por texto o nota de voz.",
    version="1.0.0",
)

# Sirve los PDFs de las fichas: /fichas/nombre_del_archivo.pdf
app.mount("/fichas", StaticFiles(directory="fichas"), name="fichas")
app.mount("/static", StaticFiles(directory="static"), name="static")

# ---------- MODELOS DE DATOS (lo que entra y sale de la API) ----------
class Pregunta(BaseModel):
    texto: str
    session_id: str = "demo"   # cada vendedor/pestaña tiene su propia conversación
    id_producto: str | None = None


class Respuesta(BaseModel):
    respuesta: str
    herramientas: list[str] = []          # qué herramientas usó el agente
    transcripcion: str | None = None      # solo cuando la pregunta llegó por audio
    evidencias: list[Evidencia] = Field(default_factory=list)
    opciones: list[OpcionFicha] = Field(default_factory=list)


class SeleccionComparacion(BaseModel):
    ids: list[str] = Field(min_length=2, max_length=2)


def producto_del_catalogo(id_producto: str):
    producto = PRODUCTOS.get(id_producto)
    if producto is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return producto


@app.exception_handler(ModelCallLimitExceededError)
def limite_del_agente(_request: Request, _error: ModelCallLimitExceededError):
    return JSONResponse(status_code=503, content={"detail": "El asistente agotó los pasos de la consulta."})


# ---------- ENDPOINTS ----------
@app.get("/health")
def health():
    """Verifica que el servicio está vivo."""
    return {"status": "ok", "productos_en_catalogo": len(catalogo)}


@app.get("/productos")
def productos(categoria: str | None = None):
    """Lista el catálogo. Filtro opcional: ?categoria=res o ?categoria=pescado"""
    return [
        {"id": p["id"], "producto": p["producto"], "proveedor": p["proveedor"],
         "categoria": p["categoria"], "url_pdf": link_pdf(p)}
        for p in catalogo
        if categoria is None or p["categoria"] == categoria
    ]


@app.post("/preguntar", response_model=Respuesta)
def preguntar(pregunta: Pregunta, response: Response):
    """Pregunta por texto al agente."""
    if pregunta.id_producto is not None:
        producto_del_catalogo(pregunta.id_producto)
    inicio = perf_counter()
    resultado = consultar(pregunta.texto, pregunta.session_id, id_producto=pregunta.id_producto)
    response.headers["Server-Timing"] = f"agente;dur={(perf_counter() - inicio) * 1000:.1f}"
    return Respuesta(**resultado)


@app.post("/audio", response_model=Respuesta)
def audio(
    response: Response, archivo: UploadFile = File(...),
    session_id: str = Form("demo"), id_producto: str | None = Form(None),
):
    """Pregunta por nota de voz (mp3, wav, m4a, ogg, webm...). Se transcribe y se pasa al agente."""
    if id_producto is not None:
        producto_del_catalogo(id_producto)
    sufijo = Path(archivo.filename or "audio.webm").suffix or ".webm"
    with tempfile.TemporaryDirectory() as carpeta:          # carpeta temporal que se borra sola
        ruta = Path(carpeta) / f"audio{sufijo}"
        ruta.write_bytes(archivo.file.read())
        inicio_transcripcion = perf_counter()
        texto = transcribir(ruta)
        duracion_transcripcion = (perf_counter() - inicio_transcripcion) * 1000
    inicio_agente = perf_counter()
    resultado = consultar(texto, session_id, id_producto=id_producto)
    duracion_agente = (perf_counter() - inicio_agente) * 1000
    response.headers["Server-Timing"] = (
        f"transcripcion;dur={duracion_transcripcion:.1f}, agente;dur={duracion_agente:.1f}"
    )
    return Respuesta(**resultado, transcripcion=texto)


@app.get("/productos/{id_producto}/ficha", response_model=FichaComparable)
def resumen_ficha(id_producto: str):
    producto = producto_del_catalogo(id_producto)
    return ficha_comparable(producto, link_pdf(producto))


@app.post("/comparar", response_model=list[FichaComparable])
def comparar_fichas(seleccion: SeleccionComparacion):
    if len(set(seleccion.ids)) != 2:
        raise HTTPException(status_code=422, detail="Selecciona dos productos distintos")
    productos = [producto_del_catalogo(id_producto) for id_producto in seleccion.ids]
    return [ficha_comparable(producto, link_pdf(producto)) for producto in productos]


def respuesta_pdf(resumen: SolicitudResumen, modo: Literal["inline", "attachment"]):
    return Response(
        generar_pdf(resumen),
        media_type="application/pdf",
        headers={"Content-Disposition": f'{modo}; filename="resumen-tecnico.pdf"', "Cache-Control": "no-store"},
    )


@app.post("/resumen-tecnico/pdf", responses={200: {"content": {"application/pdf": {}}}}, response_class=Response)
def descargar_resumen(resumen: SolicitudResumen):
    """Genera un PDF con los elementos seleccionados de la conversación."""
    return respuesta_pdf(resumen, "attachment")


@app.post("/resumen-tecnico/documento", include_in_schema=False)
def documento_resumen(datos: str = Form(...), modo: Literal["inline", "attachment"] = Form(...)):
    try:
        resumen = SolicitudResumen.model_validate_json(datos)
    except ValidationError:
        return HTMLResponse(
            '<p data-error-pdf>El resumen contiene datos que no se pudieron exportar. Revisa la selección e inténtalo de nuevo.</p>',
            status_code=422,
        )
    return respuesta_pdf(resumen, modo)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def inicio():
    """La página web para el vendedor."""
    return Path("static/index.html").read_text(encoding="utf-8")
