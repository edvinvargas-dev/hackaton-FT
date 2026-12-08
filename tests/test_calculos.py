import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from langchain_core.messages import HumanMessage, ToolMessage

from evidencia import ReferenciaFicha, RespuestaDocumentada, leer_ficha


class CalculosTest(unittest.TestCase):
    def test_omite_peso_de_tarima_inventado_y_cita_solo_peso_por_caja(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "prueba", "MLFLOW_TRACKING_URI": ""}):
            from agente import PRODUCTOS, agente, link_pdf
            from api import app

        producto = PRODUCTOS["panamei_tilapia"]
        _, ficha = leer_ficha(producto, link_pdf(producto))
        linea = next(i for i, texto in enumerate(ficha["paginas"][0], 1) if texto.startswith("Net case weight:"))
        pregunta = "¿Cuánto pesa en total en libras una tarima completa de este producto?"
        referencia = ReferenciaFicha(id_producto=producto["id"], pagina=1, linea_inicio=linea, linea_fin=linea)
        respuesta_agente = {
            "messages": [
                HumanMessage(content=pregunta),
                ToolMessage(content="Ficha consultada", name="obtener_ficha", tool_call_id="ficha", artifact=ficha),
            ],
            "structured_response": RespuestaDocumentada(
                respuesta="Una tarima completa pesa 400 libras, con 40 cajas por tarima y 10 libras por caja.",
                referencias=[referencia],
            ),
        }
        with patch.object(agente, "invoke", return_value=respuesta_agente), TestClient(app) as cliente:
            respuesta = cliente.post("/preguntar", json={"texto": pregunta, "id_producto": producto["id"]})

        self.assertEqual(respuesta.status_code, 200)
        resultado = respuesta.json()
        self.assertTrue(resultado["respuesta"].startswith("No se puede calcular el peso de una tarima completa"))
        self.assertIn("10 lb netas por caja", resultado["respuesta"])
        self.assertNotIn("400 libras", resultado["respuesta"])
        fuente, = resultado["evidencias"]
        self.assertIn("Net case weight: 10 LB", fuente["extracto"])
        self.assertEqual(fuente["url_pdf"], "/fichas/panamei_tilapia_filete.pdf#page=1")
