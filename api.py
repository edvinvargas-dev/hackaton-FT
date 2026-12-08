from pathlib import Path
import tempfile

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from agente import consultar, catalogo, link_pdf
from evidencia import Evidencia
from transcribir import transcribir
from fastapi.staticfiles import StaticFiles

app = FastAPI(
    title="Agente de Fichas Técnicas",
    description="Consulta fichas técnicas de productos cárnicos y del mar por texto o nota de voz.",
    version="1.0.0",
)

# Sirve los PDFs de las fichas: /fichas/nombre_del_archivo.pdf
app.mount("/fichas", StaticFiles(directory="fichas"), name="fichas")

# ---------- MODELOS DE DATOS (lo que entra y sale de la API) ----------
class Pregunta(BaseModel):
    texto: str
    session_id: str = "demo"   # cada vendedor/pestaña tiene su propia conversación


class Respuesta(BaseModel):
    respuesta: str
    herramientas: list[str] = []          # qué herramientas usó el agente
    transcripcion: str | None = None      # solo cuando la pregunta llegó por audio
    evidencias: list[Evidencia] = Field(default_factory=list)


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
def preguntar(pregunta: Pregunta):
    """Pregunta por texto al agente."""
    resultado = consultar(pregunta.texto, pregunta.session_id)
    return Respuesta(**resultado)


@app.post("/audio", response_model=Respuesta)
def audio(archivo: UploadFile = File(...), session_id: str = Form("demo")):
    """Pregunta por nota de voz (mp3, wav, m4a, ogg, webm...). Se transcribe y se pasa al agente."""
    sufijo = Path(archivo.filename or "audio.webm").suffix or ".webm"
    with tempfile.TemporaryDirectory() as carpeta:          # carpeta temporal que se borra sola
        ruta = Path(carpeta) / f"audio{sufijo}"
        ruta.write_bytes(archivo.file.read())
        texto = transcribir(ruta)
    resultado = consultar(texto, session_id)
    return Respuesta(**resultado, transcripcion=texto)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def inicio():
    """La página web para el vendedor."""
    return Path("static/index.html").read_text(encoding="utf-8")
