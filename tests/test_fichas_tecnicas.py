import unittest
from urllib.parse import urlsplit

from buscar import catalogo
from extraer import extraer_paginas
from fichas_tecnicas import ficha_comparable


class FichasTecnicasTest(unittest.TestCase):
    def setUp(self):
        self.productos = {producto["id"]: producto for producto in catalogo}

    def cargar(self, id_producto):
        producto = self.productos[id_producto]
        return ficha_comparable(producto, "/fichas/" + producto["archivo"])

    def test_variantes_conservan_los_plazos_y_sus_temperaturas(self):
        fresco = self.cargar("swift_short_rib_prime_fresco")
        congelado = self.cargar("swift_short_rib_prime_congelado")
        vida_fresco = next(campo.datos for campo in fresco.campos if campo.titulo == "Vida útil")
        vida_congelado = next(campo.datos for campo in congelado.campos if campo.titulo == "Vida útil")

        self.assertEqual([dato.valor for dato in vida_fresco], ["35 días a <34 °F"])
        self.assertEqual([dato.valor for dato in vida_congelado], ["35 días a <34 °F", "12 meses a <5 °F"])
        self.assertTrue(all(dato.fuente.pagina == 1 for dato in vida_congelado))
        self.assertIn("Shelf Life (<5 F): 12 Months", vida_congelado[1].fuente.extracto)

    def test_preserva_rangos_y_distingue_peso_neto_de_promedio(self):
        entrana = self.cargar("sm_entrana_gold")
        tilapia = self.cargar("panamei_tilapia")
        self.assertEqual(entrana.campos[0].datos[0].valor, "25 a 30 lb promedio por caja")
        self.assertEqual(tilapia.campos[0].datos[0].valor, "10 lb netas por caja")
        self.assertEqual(tilapia.campos[-1].datos, [])

    def test_el_catalogo_completo_tiene_datos_con_citas_del_pdf_correcto(self):
        for id_producto, producto in self.productos.items():
            with self.subTest(producto=id_producto):
                ficha = self.cargar(id_producto)
                paginas = extraer_paginas("fichas/" + producto["archivo"])
                datos = [dato for campo in ficha.campos for dato in campo.datos]
                self.assertTrue(datos)
                for dato in datos:
                    fuente = dato.fuente
                    url = urlsplit(fuente.url_pdf)
                    self.assertEqual(fuente.id_producto, id_producto)
                    self.assertEqual(url.path, "/fichas/" + producto["archivo"])
                    self.assertEqual(url.fragment, f"page={fuente.pagina}")
                    self.assertIn(fuente.extracto, paginas[fuente.pagina - 1])
