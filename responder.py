import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from buscar import buscar_producto, catalogo

load_dotenv()

llm = ChatOpenAI(
    model="openai/gpt-4o-mini",
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
    temperature=0,   # 0 = respuestas más precisas y repetibles, sin "creatividad"
)

# diccionario id -> producto, para encontrarlo rápido
PRODUCTOS = {p["id"]: p for p in catalogo}

INSTRUCCIONES = """Eres un asistente para vendedores de una distribuidora de carnes y mariscos.
Responde SOLO con información de la ficha técnica que te doy.
Si un dato no está en la ficha, di "La ficha no indica ese dato". Nunca inventes.
Responde en español, breve, para leer en el celular (la ficha puede estar en inglés).

Formato:
1. Primero responde directo la pregunta del vendedor (1-2 líneas).
2. Luego "Datos clave:" con máximo 6 viñetas: empaque/presentación, peso por pieza y por caja,
   conservación (temperatura), vida útil y lo más relevante del producto.
No incluyas links."""


def obtener_ficha(id_producto):
    p = PRODUCTOS[id_producto]
    ruta_txt = Path("textos") / (Path(p["archivo"]).stem + ".txt")
    return ruta_txt.read_text(encoding="utf-8")


def responder(pregunta):
    r = buscar_producto(pregunta)

    if r["estado"] == "no_encontrado":
        return "No encontré ese producto en el catálogo. ¿Me das otro nombre o el código?"

    if r["estado"] == "ambiguo":
        opciones = "\n".join(f"- {c['producto']}" for c in r["candidatos"][:2])
        return f"Encontré más de un producto parecido. ¿Cuál necesitas?\n{opciones}"

    p = PRODUCTOS[r["candidatos"][0]["id"]]
    ficha = obtener_ficha(p["id"])

    mensajes = [
        ("system", INSTRUCCIONES),
        ("human", f"Producto: {p['producto']} (proveedor: {p['proveedor']})\n\n"
                  f"FICHA TÉCNICA:\n{ficha}\n\n"
                  f"PREGUNTA DEL VENDEDOR: {pregunta}"),
    ]
    texto = llm.invoke(mensajes).content

    # el link lo ponemos NOSOTROS desde el catálogo, nunca el LLM
    return f"{p['producto']}\n\n{texto}\n\n📄 Ficha completa: {p['url_pdf']}"


if __name__ == "__main__":
    while True:
        pregunta = input("\nVendedor (Enter vacío para salir): ")
        if not pregunta:
            break
        print("\n" + responder(pregunta))