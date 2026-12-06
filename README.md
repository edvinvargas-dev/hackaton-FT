# Agente de Fichas Técnicas para Vendedores 🥩🐟

Proyecto para el hackatón de la universidad.

**Problema:** cuando un vendedor está con un cliente y necesita un dato de un producto (peso por caja, vida útil, empaque, origen…), tiene que buscar a mano el PDF de la ficha técnica entre muchos archivos de distintos proveedores.

**Solución:** un agente de IA al que el vendedor le pregunta por **texto o nota de voz** y que responde con las especificaciones clave del producto y el link al PDF de la ficha.

## Cómo funciona

```
🎤 Audio ──► Whisper (transcripción) ──► texto
                                           │
✍️ Texto ──────────────────────────────────┤
                                           ▼
                              Agente LangChain (LLM)
                       decide qué herramienta usar:
             ┌──────────────────┼───────────────────┐
             ▼                  ▼                   ▼
     buscar_producto      obtener_ficha      listar_productos
   (búsqueda difusa en   (texto completo de  (por categoría:
    catalogo.json)        la ficha + link)    res / pescado)
                                           │
                                           ▼
                 Respuesta: dato pedido + datos clave + 📄 link al PDF
```

## Qué hace bien

- **Tolera errores de escritura y de pronunciación**: "entrana", "short rip", "panmei", "Kulot" → encuentra el producto correcto.
- **Pregunta cuando hay ambigüedad**: si el vendedor dice "short rib" y hay 3 versiones (Choice, Prime fresco, Prime congelado), pregunta cuál.
- **Recuerda la conversación**: "¿y cuánto dura?" se refiere al producto del que se estaba hablando.
- **No inventa**: responde solo con datos de la ficha. Si un dato no está, lo dice. Si el vendedor insiste con un dato falso, se mantiene en lo que dice la ficha.
- **Se queda en su tema**: no responde preguntas fuera de las fichas técnicas.
- **Entiende el "idioma de ficha técnica"**: TI/HI (cajas por capa × capas por pallet), Production Plants, Shelf Life, etc., y responde en español aunque la ficha esté en inglés.

## Estructura del proyecto

| Archivo | Qué hace |
|---|---|
| `fichas/` | PDFs de las fichas técnicas (16 productos: Swift, San Martín, Blumar, Panamei) |
| `textos/` | Texto extraído de cada PDF |
| `extraer.py` | Extrae el texto de los PDFs con `pdfplumber` |
| `renombrar.py` | Normaliza los nombres de los PDFs (sin espacios, tildes ni mayúsculas) |
| `catalogo.json` | Lista de productos con sinónimos, proveedor, categoría y link al PDF |
| `buscar.py` | Búsqueda difusa de productos con `rapidfuzz` |
| `transcribir.py` | Convierte notas de voz a texto (ffmpeg + Whisper vía OpenRouter) |
| `agente.py` | El agente: herramientas, instrucciones, memoria y bucle de conversación |

## Cómo correrlo

Requisitos: Python 3, `ffmpeg` y una API key de [OpenRouter](https://openrouter.ai).

```bash
# 1. Entorno virtual
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
sudo apt install -y ffmpeg

# 2. API key: crear un archivo .env con esta línea
OPENROUTER_API_KEY=sk-or-...

# 3. Extraer el texto de las fichas (solo la primera vez)
python extraer.py

# 4. Conversar con el agente
python agente.py
```

Dentro del agente puedes escribir preguntas o mandar un audio:

```
Vendedor: cuanto pesa la caja de entraña
Vendedor: audio audios/prueba1.m4a
```

## Estado del proyecto

- [x] Extracción de texto de las fichas
- [x] Catálogo y búsqueda difusa
- [x] Agente con herramientas, memoria y reglas anti-alucinación
- [x] Notas de voz (Whisper)
- [ ] Bot de Telegram (para usarlo desde el celular)
- [ ] Links públicos a los PDFs en Google Drive
- [ ] Docker Compose
- [ ] Pitch y demo

## Tecnologías

Python · LangChain · OpenRouter (GPT-4.1 / GPT-4o-mini, Whisper) · rapidfuzz · pdfplumber · ffmpeg