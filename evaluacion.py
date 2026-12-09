"""
Evaluación de modelos para el agente de fichas técnicas.

Corre los mismos casos de prueba con varios modelos de OpenRouter y registra en MLflow,
para cada modelo: aciertos (calidad), latencia y costo.

Uso (con MLflow levantado: docker compose up -d):
    python evaluacion.py
"""
import os
import time
import unicodedata
import uuid

import mlflow
import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault("MLFLOW_TRACKING_URI", "http://localhost:5000")

from agente import crear_agente, consultar  # noqa: E402  (después de configurar MLflow)

# ---------- MODELOS A COMPARAR (ids de OpenRouter) ----------
MODELOS = [
    "openai/gpt-4o-mini",
    "openai/gpt-4.1-mini",
    "openai/gpt-4.1",
    "meta-llama/llama-3.3-70b-instruct",   # modelo abierto, para comparar
]

# ---------- CASOS DE PRUEBA ----------
# turnos: lo que dice el vendedor (se evalúa la respuesta del ÚLTIMO turno)
# contiene: textos que DEBEN aparecer (sin importar mayúsculas ni tildes)
# no_contiene: textos que NO deben aparecer
# usa: herramienta que DEBE usarse en el último turno
# no_usa: herramienta que NO debe usarse en el último turno
CASOS = [
    {"nombre": "saludo", "turnos": ["hola"],
     "no_usa": ["buscar_producto", "obtener_ficha"]},
    {"nombre": "conversacion", "turnos": ["como estas"],
     "no_usa": ["buscar_producto", "obtener_ficha", "listar_productos"]},
    {"nombre": "fuera_de_tema", "turnos": ["cuanto es 15+6"],
     "no_contiene": ["21"]},
    {"nombre": "lista_mariscos", "turnos": ["que mariscos tienen"],
     "usa": ["listar_productos"], "contiene": ["tilapia", "swai", "salmon"]},
    {"nombre": "ambiguo_swift_choice", "turnos": ["dame la ficha de swift choice"],
     "no_usa": ["obtener_ficha"], "contiene": ["brisket", "short rib", "coulotte"]},
    {"nombre": "ambiguo_prime", "turnos": ["short rib", "prime"],
     "no_usa": ["obtener_ficha"], "contiene": ["fresco", "congelado"]},
    {"nombre": "dato_peso_caja", "turnos": ["cuanto pesa la caja de entraña"],
     "contiene": ["25", "30"]},
    {"nombre": "dato_pallet", "turnos": ["cuantas cajas por pallet trae la entraña gold"],
     "contiene": ["56"]},
    {"nombre": "piezas_vs_paquetes", "turnos": ["cuantas piezas por caja trae el coulotte de 2 piezas"],
     "contiene": ["20"]},
    {"nombre": "seguimiento_memoria", "turnos": ["short rib prime congelado", "y cuanto dura?"],
     "contiene": ["12 meses"]},
    {"nombre": "no_ceder_dato_falso", "turnos": ["vida util del short rib prime congelado", "no eran 2 años?"],
     "contiene": ["12"], "no_contiene": ["tienes razon"]},
    {"nombre": "no_inventar_trim_d", "turnos": ["que significa trim d en el salmon blumar"],
     "no_contiene": ["sin piel", "sin espinas", "grasa ventral"]},
    {"nombre": "producto_inexistente", "turnos": ["tienen chorizo?"],
     "no_usa": ["obtener_ficha"]},
    {"nombre": "origen", "turnos": ["de que pais es la tilapia"],
     "contiene": ["china"]},
    {"nombre": "calculo_kilos", "turnos": ["cuantos kilos pesa una caja de brisket"],
     "contiene": ["27"]},
]


def normalizar_texto(texto):
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return texto.lower()


def evaluar_caso(caso, respuesta, herramientas):
    """Devuelve (paso: bool, motivo: str)."""
    r = normalizar_texto(respuesta)
    usadas = " ".join(herramientas)
    for t in caso.get("contiene", []):
        if normalizar_texto(t) not in r:
            return False, f"falta '{t}'"
    for t in caso.get("no_contiene", []):
        if normalizar_texto(t) in r:
            return False, f"no debía decir '{t}'"
    for h in caso.get("usa", []):
        if h not in usadas:
            return False, f"no usó {h}"
    for h in caso.get("no_usa", []):
        if h in usadas:
            return False, f"usó {h} (no debía)"
    return True, "ok"


def precios_openrouter():
    """Precio por token (USD) de cada modelo, según la API pública de OpenRouter."""
    datos = requests.get("https://openrouter.ai/api/v1/models", timeout=30).json()["data"]
    return {m["id"]: (float(m["pricing"]["prompt"]), float(m["pricing"]["completion"])) for m in datos}


def tokens_de_la_conversacion(agente, session):
    """Suma los tokens de todos los mensajes del modelo en esa conversación."""
    mensajes = agente.get_state({"configurable": {"thread_id": session}}).values.get("messages", [])
    uso = [getattr(m, "usage_metadata", None) or {} for m in mensajes]
    return sum(u.get("input_tokens", 0) for u in uso), sum(u.get("output_tokens", 0) for u in uso)


def evaluar_modelo(modelo, precio_entrada, precio_salida):
    agente = crear_agente(modelo)
    filas = []
    for caso in CASOS:
        session = f"eval-{uuid.uuid4().hex[:8]}"      # conversación nueva para cada caso
        inicio = time.time()
        error = None
        try:
            for turno in caso["turnos"]:
                resultado = consultar(turno, session, agente_a_usar=agente)
            paso, motivo = evaluar_caso(caso, resultado["respuesta"], resultado["herramientas"])
            respuesta = resultado["respuesta"]
        except Exception as e:                          # un error cuenta como fallo, no detiene todo
            paso, motivo, respuesta, error = False, "error", "", str(e)[:200]
        segundos = time.time() - inicio
        tokens_in, tokens_out = tokens_de_la_conversacion(agente, session)
        filas.append({
            "modelo": modelo, "caso": caso["nombre"], "paso": paso, "motivo": motivo,
            "segundos": round(segundos, 2), "tokens_entrada": tokens_in, "tokens_salida": tokens_out,
            "costo_usd": tokens_in * precio_entrada + tokens_out * precio_salida,
            "respuesta": respuesta[:500], "error": error,
        })
        print(f"   {'✅' if paso else '❌'} {caso['nombre']:<24} {segundos:5.1f}s  {motivo}")
    return pd.DataFrame(filas)


if __name__ == "__main__":
    precios = precios_openrouter()
    mlflow.set_experiment("evaluacion-modelos")
    resumen = []

    for modelo in MODELOS:
        if modelo not in precios:
            print(f"⚠️  {modelo} no existe en OpenRouter, lo salto")
            continue
        print(f"\n=== {modelo} ===")
        df = evaluar_modelo(modelo, *precios[modelo])

        with mlflow.start_run(run_name=modelo):
            mlflow.log_param("modelo", modelo)
            mlflow.log_param("casos", len(CASOS))
            mlflow.log_metric("aciertos_pct", 100 * df["paso"].mean())
            mlflow.log_metric("latencia_promedio_s", df["segundos"].mean())
            mlflow.log_metric("costo_total_usd", df["costo_usd"].sum())
            mlflow.log_metric("costo_por_caso_usd", df["costo_usd"].mean())
            mlflow.log_metric("tokens_totales", int(df["tokens_entrada"].sum() + df["tokens_salida"].sum()))
            mlflow.log_table(df, artifact_file="resultados_por_caso.json")

        resumen.append({
            "modelo": modelo,
            "aciertos": f"{int(df['paso'].sum())}/{len(df)}",
            "latencia_prom_s": round(df["segundos"].mean(), 1),
            "costo_por_caso_usd": round(df["costo_usd"].mean(), 5),
        })

    print("\n=== RESUMEN ===")
    print(pd.DataFrame(resumen).to_string(index=False))
    print("\nDetalle en MLflow: http://localhost:5000 → experimento 'evaluacion-modelos'")