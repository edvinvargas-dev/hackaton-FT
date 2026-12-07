import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
import re
import mlflow

from buscar import buscar_producto as buscar_fuzzy, catalogo

#MODELO = "openai/gpt-4o-mini"
MODELO = "openai/gpt-4.1-mini"
#MODELO = "openai/gpt-4.1"

load_dotenv()

# Si hay un servidor MLflow configurado, registra cada conversación del agente (trazas)
if os.getenv("MLFLOW_TRACKING_URI"):
    mlflow.set_experiment("agente-fichas")
    mlflow.langchain.autolog()

PRODUCTOS = {p["id"]: p for p in catalogo}

# ---------- HERRAMIENTAS ----------
# El docstring (texto entre """) es lo que el LLM lee para decidir cuándo usar cada herramienta.

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")


def link_pdf(p):
    """Link al PDF de la ficha: usa url_pdf si es un link real; si no, el que sirve nuestra API."""
    if p["url_pdf"].startswith("http"):
        return p["url_pdf"]
    return f"{BASE_URL}/fichas/{p['archivo']}"

@tool
def buscar_producto(consulta: str) -> str:
    """Busca un producto ESPECÍFICO por su nombre, marca o código (ej. 'entraña', 'short rib prime').
    NO la uses para preguntas generales como 'qué tienes', 'qué mariscos hay' o 'dame la lista':
    para eso usa listar_productos.
    Devuelve hasta 100 candidatos con su id y un puntaje (0-100) de qué tan parecidos son."""
    r = buscar_fuzzy(consulta, top=100)
    if r["estado"] == "no_encontrado":
        return "no_encontrado: ningún producto del catálogo se parece a esa consulta."
    lineas = ["candidatos (de más a menos parecido):"]
    for c in r["candidatos"]:
        lineas.append(f"- id={c['id']} | {c['producto']} | puntaje={c['puntaje']}")
    return "\n".join(lineas)


@tool
def obtener_ficha(id_producto: str) -> str:
    """Devuelve la ficha técnica completa de un producto y el link a su PDF.
    Recibe el id exacto que devolvió buscar_producto."""
    p = PRODUCTOS.get(id_producto)
    if p is None:
        return f"No existe el id '{id_producto}'. Usa buscar_producto primero."
    ruta_txt = Path("textos") / (Path(p["archivo"]).stem + ".txt")
    texto = ruta_txt.read_text(encoding="utf-8")
    return (f"PRODUCTO: {p['producto']}\nPROVEEDOR: {p['proveedor']}\n"
            f"LINK_PDF: {link_pdf(p)}\n\nFICHA TÉCNICA:\n{texto}")

@tool
def listar_productos(categoria: str = "") -> str:
    """Lista los productos del catálogo. Úsala cuando el vendedor pregunta en general
    (ej. 'qué tienes', 'qué pescados hay', 'carne', 'mariscos').
    categoria puede ser 'res', 'pescado', o vacío para listar todo."""
    cat = categoria.lower().strip()
    productos = [p for p in catalogo if not cat or p["categoria"] == cat]
    if not productos:
        return f"No hay productos en la categoría '{categoria}'. Categorías disponibles: res, pescado."
    return "\n".join(f"- {p['producto']} ({p['categoria']})" for p in productos)

# ---------- INSTRUCCIONES DEL AGENTE ----------
INSTRUCCIONES = """Eres el asistente de fichas técnicas de una distribuidora de carnes y mariscos.
Ayudas a vendedores que están con clientes y necesitan datos rápido.

Cómo trabajar:
- Si el vendedor saluda o conversa, responde breve y pregúntale qué producto necesita.
- Si el vendedor pregunta qué productos hay, pide la lista o pregunta por una categoría
  (ej. "qué mariscos tienes", "listalos", "qué carnes hay"), usa listar_productos DE INMEDIATO.
  Mostrar el catálogo SÍ es parte de tu trabajo.
- Si el mensaje parece una transcripción de audio sin sentido (palabras incoherentes, símbolos raros),
  no lo busques: responde "No entendí bien el audio, ¿puedes repetirlo?".
- Si el vendedor escribe cualquier palabra que podría ser un producto, marca, proveedor o código
 (aunque sea corta o incompleta, ej. "sm", "martin"), usa buscar_producto ANTES de decir que no existe.
- Para cualquier producto, usa SIEMPRE buscar_producto y luego obtener_ficha. Nunca respondas datos de memoria.
- Si buscar_producto devuelve varios candidatos con puntajes parecidos (diferencia menor a 10),
  NO elijas tú: pregunta cuál necesita listando las opciones.
- Si el vendedor responde algo que todavía no deja claro cuál es (ej. "choice" cuando todas
  las opciones son Choice), vuelve a preguntar. Nunca elijas el primero de la lista por defecto.
- Si el resultado es no_encontrado, dilo y pide otro nombre o código.
- Antes de llamar a obtener_ficha, verifica que la respuesta del vendedor coincida con UNA sola
  opción. Ej: si hay "Prime fresco" y "Prime congelado" y dice "prime", pregunta "¿fresco o congelado?".
- Solo ayudas con productos del catálogo. Puedes hacer cálculos SOLO si son sobre un producto
  (ej. libras a kilos, peso de varias cajas, cajas por pallet). Cualquier otro tema o cálculo:
  responde amablemente que solo ayudas con fichas técnicas.

Cómo responder:
- Usa SOLO datos de la ficha. Si un dato no está, di "La ficha no indica ese dato". Nunca inventes.
- Español, breve, para leer en el celular (la ficha puede estar en inglés).
- La PRIMERA vez que muestras un producto: responde directo (1-2 líneas), luego "Datos clave:"
  con máximo 6 viñetas (empaque, peso por pieza y por caja, conservación, vida útil, lo más
  relevante) y al final "📄 Ficha completa: " seguido del LINK_PDF copiado exacto.
- Si el vendedor hace una pregunta de SEGUIMIENTO sobre el mismo producto: responde solo eso
  en 1-2 líneas, sin repetir los Datos clave ni el link.
- Escribe el link como texto plano, sin formato [texto](url).
- Cuando un dato no esté en la ficha, di qué SÍ dice la ficha sobre ese tema.
  Ej: "La ficha solo incluye el tamaño 5-7 oz; no menciona otras medidas."
- Si te preguntan qué significa un término (ej. "Trim D", "IQF", "Choice") y la ficha NO lo
  explica, dilo así: "La ficha menciona 'Trim D' pero no explica qué incluye; revisa el PDF
  (puede tener un diagrama) o consulta al proveedor." NUNCA lo expliques con tu conocimiento.

Glosario (las fichas usan términos técnicos y vienen en inglés o español):
- Origen / país / planta = "Country of Origin", "Production Plants", "Est." (número de establecimiento).
- Paletizado / tarima = "Entarimado", "TI/HI" (TI = cajas por capa, HI = capas por pallet;
  cajas por pallet = TI × HI), "Boxes per pallet".
- Vida útil = "Shelf Life", "Product shelf-life".
- Peso por caja = "Avg Wgt/Box", "Net case weight", "Peso promedio por caja".
- Grado / calidad = "Grade", "Label Grade" (USDA Choice, Prime).
- "carne", "carne de res", "res" = categoria "res". "pescado", "mariscos", "marisco" = categoria "pescado".
- Si preguntan qué productos hay, piden la lista o el catálogo, usa listar_productos (no buscar_producto).
"""

# ---------- EL AGENTE ----------
llm = ChatOpenAI(
    model=MODELO,
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
    temperature=0,
)

agente = create_agent(
    model=llm,
    tools=[buscar_producto, obtener_ficha, listar_productos],
    system_prompt=INSTRUCCIONES,
    checkpointer=InMemorySaver(),   # memoria: recuerda la conversación
)

def consultar(texto, session_id="consola"):
    """Manda una pregunta al agente. Cada session_id tiene su propia memoria."""
    config = {"configurable": {"thread_id": session_id}}
    resultado = agente.invoke({"messages": [("user", texto)]}, config)

    # herramientas que usó en ESTE turno
    llamadas = []
    for m in reversed(resultado["messages"][:-1]):
        if m.type == "human":
            break
        llamadas = (getattr(m, "tool_calls", None) or []) + llamadas

    respuesta = resultado["messages"][-1].content
    respuesta = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1: \2", respuesta)  # [texto](url) -> texto: url
    return {
        "respuesta": respuesta,
        "herramientas": [f"{l['name']}({l['args']})" for l in llamadas],
    }


if __name__ == "__main__":
    from transcribir import transcribir

    print("Escribe tu pregunta, o 'audio ruta/al/archivo' para mandar una nota de voz.")
    while True:
        texto = input("\nVendedor (Enter vacío para salir): ")
        if not texto:
            break
        if texto.startswith("audio "):
            texto = transcribir(texto[len("audio "):].strip())
            print(f"   🎤 Entendí: {texto}")
        resultado = consultar(texto)
        for h in resultado["herramientas"]:
            print(f"   🔧 {h}")
        print("\n" + resultado["respuesta"])