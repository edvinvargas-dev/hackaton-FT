from html import escape
from io import BytesIO
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


Titulo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]
Celda = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class BloqueTexto(BaseModel):
    tipo: Literal["respuesta", "evidencia"]
    titulo: Titulo
    texto: Texto
    pregunta: Texto | None = None


class BloqueComparacion(BaseModel):
    tipo: Literal["comparacion"]
    titulo: Titulo
    columnas: tuple[Titulo, Titulo]
    filas: list[tuple[Titulo, Celda, Celda]] = Field(min_length=1, max_length=20)


class SolicitudResumen(BaseModel):
    titulo: Titulo
    bloques: list[Annotated[BloqueTexto | BloqueComparacion, Field(discriminator="tipo")]] = Field(
        min_length=1, max_length=24,
    )
    fuentes: list[Titulo] = Field(default_factory=list, max_length=100)


VERDE = colors.HexColor("#193931")
TINTA = colors.HexColor("#202b26")
TENUE = colors.HexColor("#5e6860")
BORDE = colors.HexColor("#dcded3")
ACENTO = colors.HexColor("#9b412f")

CUERPO = ParagraphStyle("Cuerpo", fontName="Helvetica", fontSize=10, leading=15, textColor=TINTA, spaceAfter=5)
TITULO = ParagraphStyle("Título", parent=CUERPO, fontName="Times-Roman", fontSize=27, leading=31,
                        textColor=VERDE, spaceAfter=18, keepWithNext=True)
MARCA = ParagraphStyle("Marca", parent=CUERPO, fontName="Helvetica-Bold", fontSize=9, leading=12,
                       textColor=ACENTO, spaceAfter=8, keepWithNext=True)
SECCION = ParagraphStyle("Sección", parent=CUERPO, fontName="Helvetica-Bold", fontSize=11, leading=15,
                         textColor=VERDE, spaceBefore=9, keepWithNext=True)
NOTA = ParagraphStyle("Nota", parent=CUERPO, fontSize=9, leading=13, textColor=TENUE)
ENCABEZADO_TABLA = ParagraphStyle("Encabezado", parent=NOTA, fontName="Helvetica-Bold", textColor=VERDE)
CELDA_TABLA = ParagraphStyle("Celda", parent=CUERPO, fontSize=9, leading=13)


def parrafo(texto, estilo):
    return Paragraph(escape(texto, quote=False).replace("\n", "<br/>"), estilo)


def tabla_comparacion(bloque, ancho):
    filas = [[parrafo(texto, ENCABEZADO_TABLA) for texto in ("Atributo", *bloque.columnas)]]
    filas.extend([parrafo(texto, CELDA_TABLA) for texto in fila] for fila in bloque.filas)
    tabla = Table(filas, colWidths=[ancho * .26, ancho * .37, ancho * .37], repeatRows=1, splitInRow=1)
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e7eee6")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f7f3")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), .4, BORDE),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return tabla


def pie_pagina(canvas, documento):
    ancho, _ = documento.pagesize
    canvas.setStrokeColor(BORDE)
    canvas.line(documento.leftMargin, 37, ancho - documento.rightMargin, 37)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(TENUE)
    canvas.drawString(documento.leftMargin, 25, "Fichas técnicas")
    canvas.drawRightString(ancho - documento.rightMargin, 25, str(documento.page))


def generar_pdf(resumen: SolicitudResumen) -> bytes:
    archivo = BytesIO()
    documento = SimpleDocTemplate(archivo, pagesize=A4, leftMargin=48, rightMargin=48,
                                  topMargin=45, bottomMargin=52, title=resumen.titulo)
    contenido = [parrafo("Resumen técnico", MARCA), parrafo(resumen.titulo, TITULO)]
    for bloque in resumen.bloques:
        contenido.append(parrafo(bloque.titulo, SECCION))
        if isinstance(bloque, BloqueComparacion):
            contenido.append(tabla_comparacion(bloque, documento.width - 12))
            contenido.append(Spacer(1, 5))
            continue
        if bloque.pregunta:
            contenido.append(parrafo(bloque.pregunta, NOTA))
        contenido.extend(parrafo(linea, CUERPO) for linea in bloque.texto.splitlines() if linea.strip())
    if resumen.fuentes:
        contenido.append(parrafo("Referencias", SECCION))
        contenido.extend(parrafo(fuente, NOTA) for fuente in resumen.fuentes)
    documento.build(contenido, onFirstPage=pie_pagina, onLaterPages=pie_pagina)
    return archivo.getvalue()
