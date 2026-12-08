from functools import lru_cache
from pathlib import Path
import pdfplumber


def extraer_paginas(ruta_pdf):
    ruta = Path(ruta_pdf).resolve()
    estado = ruta.stat()
    revision = (estado.st_ino, estado.st_size, estado.st_mtime_ns, estado.st_ctime_ns)
    return list(_extraer_paginas(ruta, revision))


@lru_cache(maxsize=128)
def _extraer_paginas(ruta_pdf, revision):
    """Reutiliza el texto de la misma revisión manteniendo la numeración del PDF."""
    with pdfplumber.open(ruta_pdf) as pdf:
        return tuple(pagina.extract_text() or "" for pagina in pdf.pages)


if __name__ == "__main__":
    for pdf_path in Path("fichas").glob("*.pdf"):
        texto_completo = "\n".join(extraer_paginas(pdf_path))
        salida = Path("textos") / (pdf_path.stem + ".txt")
        salida.write_text(texto_completo, encoding="utf-8")
        print(f"OK: {pdf_path.name} -> {salida.name} ({len(texto_completo)} caracteres)")
