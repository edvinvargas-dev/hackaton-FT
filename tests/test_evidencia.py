import json
import unittest
from pathlib import Path
from unittest.mock import patch

from evidencia import ReferenciaFicha, leer_ficha, resolver_evidencias


def referencia(id_producto, pagina, inicio, fin):
    return ReferenciaFicha(id_producto=id_producto, pagina=pagina, linea_inicio=inicio, linea_fin=fin)


class EvidenciaTest(unittest.TestCase):
    def test_todas_las_fichas_permiten_citar_sus_paginas(self):
        catalogo = json.loads(Path("catalogo.json").read_text(encoding="utf-8"))
        for producto in catalogo:
            with self.subTest(producto=producto["id"]):
                id_producto = producto["id"]
                texto, ficha = leer_ficha(producto, "/ficha-completa")
                pagina, lineas = next(
                    (numero, lineas) for numero, lineas in enumerate(ficha["paginas"], 1) if lineas
                )
                self.assertIn(f"PÁGINA {pagina}\n1 | ", texto)
                evidencias = resolver_evidencias(
                    [referencia(id_producto, pagina, 1, 1)], {id_producto: ficha}
                )
                self.assertEqual(len(evidencias), 1)
                self.assertEqual(evidencias[0].extracto, lineas[0].strip())
                self.assertEqual(evidencias[0].url_pdf, f"/fichas/{producto['archivo']}#page={pagina}")

    def test_pagina_vacia_no_desplaza_numero_de_pagina(self):
        producto = {"id": "ejemplo", "producto": "Ejemplo", "archivo": "ejemplo.pdf"}
        with patch("evidencia.extraer_paginas", return_value=["", "Vida útil: 20 días\nA menos de 5 °C"]):
            _, ficha = leer_ficha(producto, "/ficha-completa")
        cita = referencia("ejemplo", 2, 1, 2)
        evidencias = resolver_evidencias([cita, cita], {"ejemplo": ficha})
        self.assertEqual(len(evidencias), 1)
        self.assertEqual(evidencias[0].pagina, 2)
        self.assertEqual(evidencias[0].extracto, "Vida útil: 20 días\nA menos de 5 °C")

    def test_referencia_invalida_devuelve_solo_ficha_completa(self):
        producto = {"id": "ejemplo", "producto": "Ejemplo", "archivo": "ejemplo.pdf"}
        with patch("evidencia.extraer_paginas", return_value=["Dato\n" * 10]):
            _, ficha = leer_ficha(producto, "/ficha-completa")
        evidencias = resolver_evidencias(
            [
                referencia("otro", 1, 1, 1),
                referencia("ejemplo", 8, 1, 1),
                referencia("ejemplo", 1, 9, 11),
                referencia("ejemplo", 1, 2, 1),
                referencia("ejemplo", 1, 1, 9),
                referencia("ejemplo", 0, 1, 1),
            ],
            {"ejemplo": ficha},
        )
        self.assertEqual(len(evidencias), 1)
        self.assertIsNone(evidencias[0].pagina)
        self.assertIsNone(evidencias[0].extracto)
        self.assertEqual(evidencias[0].url_pdf, "/ficha-completa")

    def test_respaldo_de_texto_conserva_palabras_y_evita_paginas(self):
        producto = {"id": "brisket", "producto": "Brisket Swift", "archivo": "swift_brisket_choice.pdf"}
        with patch("evidencia.extraer_paginas", side_effect=FileNotFoundError):
            texto, ficha = leer_ficha(producto, "/ficha-completa")
        self.assertIn("Avg Wgt/Box (lbs): 60", texto)
        evidencias = resolver_evidencias([referencia("brisket", 1, 19, 19)], {"brisket": ficha})
        self.assertIsNone(evidencias[0].pagina)
        self.assertIsNone(evidencias[0].extracto)

    def test_referencia_sin_ficha_consultada_no_genera_evidencia(self):
        evidencias = resolver_evidencias([referencia("ejemplo", 1, 1, 1)], {})
        self.assertEqual(evidencias, [])

    def test_cita_literal_conserva_lineas_de_continuacion(self):
        producto = {"id": "ejemplo", "producto": "Ejemplo", "archivo": "ejemplo.pdf"}
        with patch("evidencia.extraer_paginas", return_value=["Conservar a\nTemperatura:\nmenos de 5 °C"]):
            _, ficha = leer_ficha(producto, "/ficha-completa")
        evidencias = resolver_evidencias(
            [referencia("ejemplo", 1, 1, 1)], {"ejemplo": ficha}, lineas_de_continuacion=2
        )
        self.assertEqual(evidencias[0].extracto, "Conservar a\nTemperatura:\nmenos de 5 °C")
        self.assertEqual(evidencias[0].pagina, 1)

    def test_cita_breve_muestra_el_renglon_previo_como_contexto(self):
        producto = {"id": "ejemplo", "producto": "Ejemplo", "archivo": "ejemplo.pdf"}
        with patch("evidencia.extraer_paginas", return_value=["Piezas por bolsa: 1\nBolsas por caja: 4"]):
            _, ficha = leer_ficha(producto, "/ficha-completa")
        evidencias = resolver_evidencias([referencia("ejemplo", 1, 2, 2)], {"ejemplo": ficha})
        self.assertEqual(evidencias[0].extracto, "Piezas por bolsa: 1\nBolsas por caja: 4")

    def test_ficha_de_un_turno_previo_solo_se_muestra_con_referencia_valida(self):
        producto = {"id": "ejemplo", "producto": "Ejemplo", "archivo": "ejemplo.pdf"}
        with patch("evidencia.extraer_paginas", return_value=["Dato"]):
            _, ficha = leer_ficha(producto, "/ficha-completa")
        evidencias = resolver_evidencias(
            [referencia("ejemplo", 2, 1, 1)], {"ejemplo": ficha}, mostrar_ficha_completa=False
        )
        self.assertEqual(evidencias, [])
