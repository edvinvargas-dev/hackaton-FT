FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir faster-whisper==1.2.1 fastapi uvicorn
COPY servidor.py .
CMD ["uvicorn", "servidor:app", "--host", "0.0.0.0", "--port", "8080"]
