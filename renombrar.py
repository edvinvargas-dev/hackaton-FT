from pathlib import Path
import unicodedata
import re

PRUEBA = False   # True = solo muestra los cambios. False = renombra de verdad.

for archivo in Path("fichas").iterdir():
    if not archivo.is_file():
        continue

    # quitar tildes y eñes: "ENTRAÑA" -> "ENTRANA"
    nombre = unicodedata.normalize("NFKD", archivo.stem).encode("ascii", "ignore").decode()
    # minúsculas, y todo lo que no sea letra o número -> "_"
    nombre = re.sub(r"[^a-z0-9]+", "_", nombre.lower()).strip("_")

    nuevo = archivo.with_name(nombre + archivo.suffix.lower())

    if nuevo == archivo:
        continue
    if nuevo.exists():
        print(f"YA EXISTE, lo salto: {archivo.name} -> {nuevo.name}")
        continue

    print(f"{archivo.name}  ->  {nuevo.name}")
    if not PRUEBA:
        archivo.rename(nuevo)