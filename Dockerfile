FROM python:3.14-slim

# ffmpeg: para convertir las notas de voz (webm, m4a, ogg) a mp3
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Primero las librerías (cambian poco)...
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ...y al final el código (cambia seguido)
COPY . .

EXPOSE 8000
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]