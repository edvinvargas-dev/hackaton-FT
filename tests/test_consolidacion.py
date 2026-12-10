import os
import unittest
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_openai import ChatOpenAI

import buscar
from extraer import extraer_paginas


class ConsolidacionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "prueba", "MLFLOW_TRACKING_URI": ""}):
            from agente import agente
            from api import app
        cls.agente = agente
        cls.tipo_modelo = ChatOpenAI
        cls.app = app

    def test_variantes_exactas_se_resuelven_sin_modelo_y_quedan_en_memoria(self):
        sesion = uuid4().hex
        with patch.object(self.tipo_modelo, "_generate", side_effect=AssertionError("Llamada al modelo")):
            with TestClient(self.app) as cliente:
                respuesta = cliente.post("/preguntar", json={"texto": "Short Rib", "session_id": sesion})

        self.assertEqual(respuesta.status_code, 200)
        resultado = respuesta.json()
        self.assertEqual(len(resultado["opciones"]), 3)
        estado = self.agente.get_state({"configurable": {"thread_id": sesion}})
        self.assertEqual([mensaje.type for mensaje in estado.values["messages"]], ["human", "ai"])
        self.assertIn("Prime (congelado)", estado.values["messages"][-1].content)

    def test_bucle_del_modelo_devuelve_error_y_permite_otra_consulta(self):
        def bucle(*args, **kwargs):
            mensaje = AIMessage(content="", tool_calls=[{
                "name": "buscar_producto", "args": {"consulta": "Brisket"}, "id": uuid4().hex,
            }])
            return ChatResult(generations=[ChatGeneration(message=mensaje)])

        sesion = uuid4().hex
        with TestClient(self.app) as cliente:
            with patch.object(self.tipo_modelo, "_generate", side_effect=bucle) as modelo:
                error = cliente.post("/preguntar", json={"texto": "consulta repetida", "session_id": sesion})
            self.assertEqual(error.status_code, 503)
            self.assertEqual(modelo.call_count, 12)

            mensaje = AIMessage(content="", tool_calls=[{
                "name": "RespuestaDocumentada", "args": {"respuesta": "Contiene cuatro piezas por caja.", "referencias": []},
                "id": uuid4().hex,
            }])
            final = ChatResult(generations=[ChatGeneration(message=mensaje)])
            with patch.object(self.tipo_modelo, "_generate", return_value=final) as modelo:
                respuesta = cliente.post("/preguntar", json={
                    "texto": "¿Cuántas piezas por caja trae Brisket Swift Choice?", "session_id": sesion,
                })
            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(modelo.call_count, 1)

    def test_tarima_sin_datos_con_ficha_seleccionada_se_resuelve_sin_modelo(self):
        datos = {
            "texto": "¿Cuánto pesa en total en libras una tarima completa de este producto?",
            "id_producto": "panamei_tilapia",
            "session_id": uuid4().hex,
        }
        with patch.object(self.tipo_modelo, "_generate", side_effect=AssertionError("Llamada al modelo")):
            with TestClient(self.app) as cliente:
                respuesta = cliente.post("/preguntar", json=datos)

        self.assertEqual(respuesta.status_code, 200)
        resultado = respuesta.json()
        self.assertIn("no indica cuántas cajas contiene", resultado["respuesta"])
        self.assertIn("10 lb netas por caja", resultado["respuesta"])
        self.assertEqual(resultado["herramientas"], [])
        self.assertEqual(resultado["evidencias"][0]["pagina"], 1)

    def test_el_cache_se_invalida_si_se_reemplaza_el_pdf(self):
        with TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "ficha.pdf"
            copyfile("fichas/panamei_tilapia_filete.pdf", ruta)
            paginas = extraer_paginas(ruta)
            self.assertIn("Net case weight: 10 LB", paginas[0])
            paginas.clear()
            self.assertIn("Net case weight: 10 LB", extraer_paginas(ruta)[0])
            copyfile("fichas/panamei_swai_filete.pdf", ruta)
            self.assertIn("Net case weight: 15 LB", extraer_paginas(ruta)[0])

    def test_nombre_o_id_exacto_distingue_variantes_en_catalogo_ampliado(self):
        fichas = [{
            "id": f"merluza_lote_{lote:03}", "producto": f"Merluza austral lote {lote:03}",
            "sinonimos": ["merluza"], "proveedor": "Ejemplo",
        } for lote in range(100)]
        with patch.object(buscar, "catalogo", fichas):
            for consulta in ("Merluza austral lote 083", "merluza_lote_083"):
                with self.subTest(consulta=consulta):
                    resultado = buscar.buscar_producto(consulta)
                    self.assertEqual(resultado["estado"], "encontrado")
                    self.assertEqual(resultado["candidatos"][0]["id"], "merluza_lote_083")
            self.assertEqual(buscar.buscar_producto("merluza")["estado"], "ambiguo")
