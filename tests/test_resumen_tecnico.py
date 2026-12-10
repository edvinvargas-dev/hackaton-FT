from io import BytesIO
import json
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import pdfplumber


class ResumenTecnicoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "prueba", "MLFLOW_TRACKING_URI": ""}):
            from api import app
        cls.app = app

    def test_descarga_resumen_con_tabla_condiciones_y_referencias(self):
        datos = {
            "titulo": "Comparación técnica · Short Rib Prime",
            "bloques": [
                {
                    "tipo": "comparacion",
                    "titulo": "Comparación de fichas",
                    "columnas": ["Fresco", "Congelado"],
                    "filas": [["Vida útil", "35 días a <34 °F", "12 meses a <5 °F"]],
                },
                {
                    "tipo": "respuesta",
                    "titulo": "Peso para dos cajas",
                    "texto": "Peso total estimado: 106 lb.",
                    "pregunta": "¿Cuánto pesan dos cajas?",
                },
            ],
            "fuentes": ["Short Rib Prime (congelado) · pág. 1"],
        }
        with TestClient(self.app) as cliente:
            respuesta = cliente.post("/resumen-tecnico/pdf", json=datos)

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.headers["content-type"], "application/pdf")
        self.assertIn("attachment", respuesta.headers["content-disposition"])
        self.assertEqual(respuesta.headers["cache-control"], "no-store")
        self.assertTrue(respuesta.content.startswith(b"%PDF-"))
        with pdfplumber.open(BytesIO(respuesta.content)) as pdf:
            self.assertEqual(len(pdf.pages), 1)
            texto = pdf.pages[0].extract_text()

        for fragmento in (datos["titulo"], "35 días a <34 °F", "12 meses a <5 °F", "106 lb",
                          "¿Cuánto pesan dos cajas?", datos["fuentes"][0]):
            self.assertIn(fragmento, texto)

    def test_rechaza_documentos_sin_seleccion(self):
        with TestClient(self.app) as cliente:
            respuesta = cliente.post("/resumen-tecnico/pdf", json={"titulo": "Resumen", "bloques": []})
        self.assertEqual(respuesta.status_code, 422)

    def test_formulario_abre_y_descarga_el_pdf_directamente(self):
        datos = {
            "titulo": "Resumen técnico",
            "bloques": [{"tipo": "respuesta", "titulo": "Vida útil", "texto": "12 meses por debajo de 5 °F."}],
        }
        with TestClient(self.app) as cliente:
            for modo in ("inline", "attachment"):
                with self.subTest(modo=modo):
                    respuesta = cliente.post(
                        "/resumen-tecnico/documento", data={"datos": json.dumps(datos), "modo": modo},
                    )
                    self.assertEqual(respuesta.status_code, 200)
                    self.assertEqual(respuesta.headers["content-type"], "application/pdf")
                    self.assertTrue(respuesta.headers["content-disposition"].startswith(f"{modo};"))
                    self.assertTrue(respuesta.content.startswith(b"%PDF-"))

    def test_formulario_devuelve_error_legible_si_el_resumen_es_invalido(self):
        with TestClient(self.app) as cliente:
            respuesta = cliente.post("/resumen-tecnico/documento", data={"datos": "{}", "modo": "inline"})
        self.assertEqual(respuesta.status_code, 422)
        self.assertIn("data-error-pdf", respuesta.text)
        self.assertIn("Revisa la selección", respuesta.text)

    def test_pagina_con_texto_extenso_sin_perder_la_ultima_cita(self):
        bloque = {
            "tipo": "evidencia",
            "titulo": "Extracto técnico",
            "texto": "Conservación, condiciones y empaque.\n" * 75 + "Último renglón del extracto.",
        }
        datos = {"titulo": "Resumen extenso", "bloques": [bloque], "fuentes": ["Ficha técnica · pág. 3"]}
        with TestClient(self.app) as cliente:
            respuesta = cliente.post("/resumen-tecnico/pdf", json=datos)

        self.assertEqual(respuesta.status_code, 200)
        with pdfplumber.open(BytesIO(respuesta.content)) as pdf:
            self.assertGreater(len(pdf.pages), 1)
            final = pdf.pages[-1].extract_text()
        self.assertIn("Último renglón del extracto.", final)
        self.assertIn("Ficha técnica · pág. 3", final)
