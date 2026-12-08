from pathlib import Path
import pdfplumber

def extraer_paginas(ruta_pdf):
    with pdfplumber.open(ruta_pdf) as pdf:
        return [pagina.extract_text() or "" for pagina in pdf.pages]


if __name__ == "__main__":
    for pdf_path in Path("fichas").glob("*.pdf"):
        texto_completo = "\n".join(extraer_paginas(pdf_path))
        salida = Path("textos") / (pdf_path.stem + ".txt")
        salida.write_text(texto_completo, encoding="utf-8")
        print(f"OK: {pdf_path.name} -> {salida.name} ({len(texto_completo)} caracteres)")
