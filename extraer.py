from pathlib import Path
import pdfplumber

carpeta_pdfs = Path("fichas")
carpeta_textos = Path("textos")

for pdf_path in carpeta_pdfs.glob("*.pdf"):          # 1) todos los archivos que terminan en .pdf
    with pdfplumber.open(pdf_path) as pdf:
        paginas = []
        for pagina in pdf.pages:                     # 2) pdf.pages es la lista de páginas
            texto = pagina.extract_text()            # 3) extrae el texto de esa página
            paginas.append(texto or "")

    texto_completo = "\n".join(paginas)

    salida = carpeta_textos / (pdf_path.stem + ".txt")   # 4) .stem = nombre sin extensión
    salida.write_text(texto_completo, encoding="utf-8")
    print(f"OK: {pdf_path.name} -> {salida.name} ({len(texto_completo)} caracteres)")