# Agente de Fichas Técnicas para Vendedores 🥩🐟

Hackathon · Product Development · Maestría en Ciencia de Datos · Universidad Galileo

**Problema:** cuando un vendedor está con un cliente y necesita un dato de un producto (peso por caja, vida útil, empaque, origen, paletizado…), tiene que buscar a mano el PDF de la ficha técnica entre muchos archivos de distintos proveedores, en inglés y en español.

**Solución:** un agente de IA al que el vendedor le pregunta por **texto o nota de voz**, desde el navegador, y que responde con el dato exacto y las especificaciones clave del producto, tomadas **solo** de la ficha técnica.

---

## 🚀 Cómo levantarlo (un solo comando)

**Requisitos:** [Docker Desktop](https://www.docker.com/products/docker-desktop/) y una API key de [OpenRouter](https://openrouter.ai/keys).

```bash
git clone https://github.com/edvinvargas-dev/hackaton-FT.git
cd hackaton-FT
cp .env.example .env          # luego abre .env y pon tu OPENROUTER_API_KEY
docker compose up -d --build
```

Cuando termine (la primera vez tarda unos minutos):

| Qué | Dónde |
|---|---|
| 💬 App del vendedor (texto y voz) | http://localhost:8000 |
| 📚 Documentación de la API | http://localhost:8000/docs |
| 📊 MLflow (trazas del agente) | http://localhost:5000 |

Para apagar todo: `docker compose down`

### Variables de entorno (`.env`)

| Variable | Obligatoria | Para qué |
|---|---|---|
| `OPENROUTER_API_KEY` | ✅ | Llave de OpenRouter (LLM y Whisper) |
| `BASE_URL` | No | Dirección con la que se arman los links a los PDFs. Por defecto `http://localhost:8000`. Si la app se abre desde otro dispositivo de la red (ej. un celular), poner la IP de la computadora: `http://192.168.1.50:8000` |

---

## 🏗️ Arquitectura

```
                        docker compose up
┌──────────────────────────────────────────────────────────────────┐
│                                                                  │
│  Navegador ──► FastAPI (imagen propia) ──► Agente LangChain      │
│  (texto / 🎤)        │                         │                 │
│                      │                         ├─ buscar_producto │
│                      │                         ├─ obtener_ficha   │
│                      │                         └─ listar_productos│
│                      │                         │                 │
│                      │                  trazas ▼                 │
│                      │                     MLflow (imagen oficial)│
└──────────────────────┼─────────────────────────┼─────────────────┘
                       ▼                         ▼
              OpenRouter: Whisper         OpenRouter: LLM
              (voz → texto)               (razonamiento del agente)
```

**Flujo de una pregunta:**
1. El vendedor escribe o graba una nota de voz en el navegador.
2. Si es audio: `ffmpeg` lo convierte y **Whisper** (vía OpenRouter) lo transcribe, con una lista de vocabulario para nombres como *Coulotte*, *Brisket* o *Swai*.
3. El **agente de LangChain** decide qué herramienta usar:
   - `buscar_producto`: búsqueda difusa (`rapidfuzz`) en el catálogo; tolera errores de escritura y de pronunciación.
   - `obtener_ficha`: entrega al modelo el texto completo de la ficha técnica.
   - `listar_productos`: muestra el catálogo por categoría (res / pescado).
4. El modelo responde **solo con datos de la ficha**. Cada paso queda registrado en **MLflow**.

---

## ✨ Qué hace bien

- **Tolera errores**: "entrana", "short rip", "panmei", "Kulot" → encuentra el producto correcto.
- **Pregunta cuando hay ambigüedad**: si el vendedor dice "short rib" y hay 3 versiones (Choice, Prime fresco, Prime congelado), pregunta cuál.
- **Recuerda la conversación**: "¿y cuánto dura?" se refiere al producto del que se estaba hablando. Cada pestaña del navegador tiene su propia memoria (`session_id`).
- **No inventa**: si un dato no está en la ficha, lo dice. Si el vendedor insiste con un dato falso ("¿no eran 2 años?"), se mantiene en lo que dice la ficha.
- **Se queda en su tema**: no responde preguntas fuera de las fichas técnicas.
- **Entiende el "idioma de ficha técnica"**: TI/HI (cajas por capa × capas por pallet), *Production Plants*, *Shelf Life*, *PC per package*… y responde en español aunque la ficha esté en inglés.
- **Link directo a la ficha**: cada respuesta termina con un link al PDF original, servido por la propia API, para que el vendedor pueda verlo o reenviarlo al cliente.
---

## 🔌 Endpoints de la API

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/` | Página web del vendedor |
| `POST` | `/preguntar` | Pregunta por texto. Body: `{"texto": "...", "session_id": "..."}` |
| `POST` | `/audio` | Pregunta por nota de voz (multipart: `archivo`, `session_id`) |
| `GET` | `/productos` | Catálogo completo. Filtro opcional: `?categoria=res` o `?categoria=pescado` |
| `GET` | `/health` | Estado del servicio |
| `GET` | `/fichas/{archivo}.pdf` | PDF original de la ficha técnica (el link que da el agente) |

Documentación interactiva en **http://localhost:8000/docs**.

---

## 📁 Estructura del proyecto

| Archivo | Qué hace |
|---|---|
| `api.py` | API con FastAPI: endpoints y página web |
| `agente.py` | El agente: herramientas, instrucciones, memoria y trazas de MLflow |
| `buscar.py` | Búsqueda difusa de productos con `rapidfuzz` |
| `transcribir.py` | Notas de voz → texto (ffmpeg + Whisper vía OpenRouter) |
| `catalogo.json` | Productos con sinónimos, proveedor, categoría y link al PDF |
| `static/index.html` | Interfaz web (chat con texto y micrófono) |
| `fichas/` | PDFs de las fichas técnicas (16 productos: Swift, San Martín, Blumar, Panamei) |
| `textos/` | Texto extraído de cada PDF |
| `extraer.py` | Extrae el texto de los PDFs con `pdfplumber` |
| `renombrar.py` | Normaliza los nombres de los PDFs |
| `Dockerfile` | Imagen propia de la API (Python + ffmpeg) |
| `docker-compose.yml` | Levanta la API y MLflow con un solo comando |
| `.env.example` | Variables de entorno necesarias (sin claves reales) |

---

## 🧑‍💻 Desarrollo sin Docker (opcional)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
sudo apt install -y ffmpeg

python extraer.py              # solo si agregas fichas nuevas a fichas/
uvicorn api:app --reload       # app en http://localhost:8000
python agente.py               # o conversar desde la terminal
```

---

## 🧰 Herramientas del curso

| Herramienta | Para qué la usamos |
|---|---|
| **FastAPI** | Exponer el agente como API documentada |
| **Docker / Compose** | Imagen propia de la API + MLflow oficial, todo con un comando |
| **LangChain** | Agente con 3 herramientas, memoria por sesión e instrucciones |
| **OpenRouter** | Acceso al LLM y a Whisper con una sola clave |
| **MLflow** | Trazas de cada conversación (herramientas usadas, latencia, tokens) y comparación de modelos |
| **Git / GitHub** | Control de versiones con ramas y Pull Requests |

---

## 📌 Estado del proyecto

- [x] Extracción de texto de las fichas y catálogo con búsqueda difusa
- [x] Agente con herramientas, memoria y reglas anti-alucinación
- [x] Notas de voz (Whisper)
- [x] API con FastAPI e interfaz web
- [x] Docker Compose (API + MLflow)
- [x] Trazas del agente en MLflow
- [x] Links directos a los PDFs de las fichas
- [ ] Evaluación y comparación de modelos en MLflow (calidad, latencia, costo)
- [ ] Licencia y repositorio público