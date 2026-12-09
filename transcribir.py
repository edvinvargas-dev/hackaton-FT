import base64
import os
import subprocess
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()


def a_mp3(ruta):
    """Si el audio no es mp3 o wav (ej. .ogg de Telegram, .m4a de Windows), lo convierte con ffmpeg."""
    ruta = Path(ruta)
    if ruta.suffix.lower() in (".mp3", ".wav"):
        return ruta
    salida = ruta.with_suffix(".mp3")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(ruta), str(salida)], check=True)
    return salida


def transcribir(ruta_audio):
    url_local = os.getenv("WHISPER_LOCAL_URL")
    if url_local:
        respuesta = requests.post(
            url_local,
            data=Path(ruta_audio).read_bytes(),
            headers={"Content-Type": "application/octet-stream"},
            timeout=(5, 240),
        )
        respuesta.raise_for_status()
        return respuesta.json()["text"]
    ruta = a_mp3(ruta_audio)
    audio_b64 = base64.b64encode(ruta.read_bytes()).decode("utf-8")   # el audio viaja como texto

    respuesta = requests.post(
        "https://openrouter.ai/api/v1/audio/transcriptions",
        headers={"Authorization": f"Bearer {os.getenv('OPENROUTER_API_KEY')}"},
        json={
            "model": "openai/whisper-1",
            "input_audio": {"data": audio_b64, "format": ruta.suffix[1:].lower()},
            "language": "es",
            "prompt": "Coulotte, Choice, Prime, Swift, Brisket, Short Rib, Blumar, Panamei, San Martín, Entraña, Bolovique, Badilla, Tilapia, Swai",
        },
        timeout=60,
    )
    respuesta.raise_for_status()   # si hubo error (401, 404...), lo muestra claro
    return respuesta.json()["text"]


if __name__ == "__main__":
    print(transcribir(sys.argv[1]))