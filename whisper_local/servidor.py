from io import BytesIO
from threading import Lock

from fastapi import Body, FastAPI
from faster_whisper import WhisperModel

app = FastAPI()
modelo = None
turno = Lock()


@app.get("/health")
def salud():
    return {"estado": "ok"}


@app.post("/transcribir")
def transcribir(audio: bytes = Body(media_type="application/octet-stream")):
    global modelo
    with turno:
        if modelo is None:
            modelo = WhisperModel(
                "base", device="cpu", compute_type="int8",
                download_root="/modelos",
            )
        segmentos, _ = modelo.transcribe(BytesIO(audio), language="es", beam_size=1)
        texto = " ".join(segmento.text.strip() for segmento in segmentos)
    return {"text": texto}
