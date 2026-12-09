# Agente de Fichas Técnicas para Vendedores 🥩🐟

Hackathon · Product Development · Maestría en Ciencia de Datos · Universidad Galileo

Cuando un vendedor necesita confirmar el peso, la vida útil o el empaque de un producto, suele tener que buscar el dato entre varios PDF. Este asistente permite consultar las **16 fichas del catálogo por texto o nota de voz**, desde el navegador y en español.

## 🚀 Cómo levantarlo

Necesitas Docker con Compose v2 y una [clave de OpenRouter](https://openrouter.ai/keys) habilitada para GPT‑4.1 mini y Whisper. Si usas WSL2, activa la integración de Docker Desktop con tu distribución.

1. Clona el repositorio y prepara el archivo de configuración.

   ```bash
   git clone https://github.com/edvinvargas-dev/hackaton-FT.git
   cd hackaton-FT
   cp .env.example .env
   ```

2. Abre `.env`, configura `OPENROUTER_API_KEY` y levanta los servicios.

   ```bash
   docker compose up -d --build
   ```

3. Abre la aplicación. Concede permiso al micrófono cuando uses una nota de voz.

   | Servicio | Dirección |
   |---|---|
   | 💬 Chat del vendedor | [localhost:8000](http://localhost:8000) |
   | 📚 API interactiva | [localhost:8000/docs](http://localhost:8000/docs) |
   | 📊 Trazas en MLflow | [localhost:5000](http://localhost:5000) |

Usa `docker compose ps` para comprobar el estado y `docker compose down` para detener los servicios. Si sirves la API en otra dirección, puedes configurar `BASE_URL` en `.env` para los enlaces a fichas completas.

## ✨ Qué puedes hacer

- **Consultar por texto o voz** datos como empaque, peso y conservación. El chat recuerda el producto para preguntas de seguimiento.
- **Ver la evidencia** y abrir la página exacta del PDF cuando la cita se puede verificar.
- **Elegir y comparar variantes** lado a lado. Escribe «Short Rib» para ver las opciones de ese corte.
- **Calcular pesos y cantidades** con los datos de la ficha. Pregunta «¿Cuánto pesan dos cajas de Entraña Gold?» para ver cómo se presenta un rango estimado.

## 🏗️ Cómo funciona

FastAPI sirve el chat y los PDF. El agente de LangChain busca en el catálogo con RapidFuzz y consulta el texto extraído con pdfplumber. OpenRouter conecta GPT‑4.1 mini para las respuestas y Whisper para transcribir las notas de voz. La comparación se ejecuta localmente y MLflow registra las trazas del agente.

Para agregar una ficha, guarda el PDF en `fichas/`, crea su entrada en `catalogo.json` y reconstruye la API con `docker compose up -d --build`. El comparador muestra los atributos que puede verificar.

## Transcripción local con Whisper

Para activar el servicio de voz en Docker, ejecutar:

    docker compose -f docker-compose.yml -f compose.whisper-local.yml up -d --build

En la primera grabación, Faster Whisper descarga el modelo base y lo
guarda en un volumen de Docker. El audio se transcribe en el equipo.
OpenRouter sigue configurándose en .env para las consultas del chat.
