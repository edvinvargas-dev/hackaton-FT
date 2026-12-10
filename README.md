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

### 📱 Probar la app desde el teléfono (opcional)

1. Instala `cloudflared` una sola vez en la computadora donde corre la app. En Ubuntu/WSL2 para x86-64, descarga el `.deb` amd64 y ejecuta `sudo apt install ./cloudflared-linux-amd64.deb` desde la carpeta de descarga. [Descargas oficiales de Cloudflare](https://developers.cloudflare.com/tunnel/downloads/).
2. Con la app levantada, ejecuta este comando en una terminal nueva de la computadora.

   ```bash
   cloudflared tunnel --url http://localhost:8000
   ```

3. Abre en el navegador del teléfono la URL `https://…trycloudflare.com` que imprime la terminal. Concede permiso al micrófono para enviar notas de voz.

Si algún enlace a una ficha completa apunta a `localhost`, configura `BASE_URL` en `.env` con la URL HTTPS del túnel y ejecuta `docker compose up -d --force-recreate api` desde el repositorio.

La URL cambia cada vez que abres el túnel. Compártela solo con quienes harán la prueba, porque cualquier persona con el enlace puede usar la app y consumir tus créditos de OpenRouter. Pulsa `Ctrl+C` en la terminal del túnel para cerrarlo al terminar.

## ✨ Qué puedes hacer

- **Consultar por texto o voz** datos como empaque, peso y conservación. El chat recuerda el producto para preguntas de seguimiento.
- **Ver la evidencia** y abrir la página exacta del PDF cuando la cita se puede verificar.
- **Elegir y comparar variantes** lado a lado. Escribe «Short Rib» para ver las opciones de ese corte.
- **Calcular pesos y cantidades** con los datos de la ficha. Pregunta «¿Cuánto pesan dos cajas de Entraña Gold?» para ver cómo se presenta un rango estimado.
- **Generar un resumen técnico de la conversación** y descargarlo en PDF.

## 🏗️ Cómo funciona

FastAPI sirve el chat y los PDF. El agente de LangChain busca en el catálogo con RapidFuzz y consulta el texto extraído con pdfplumber. OpenRouter conecta GPT‑4.1 mini para las respuestas y Whisper para transcribir las notas de voz. La comparación se ejecuta localmente y MLflow registra las trazas del agente.

Para agregar una ficha, guarda el PDF en `fichas/`, crea su entrada en `catalogo.json` y reconstruye la API con `docker compose up -d --build`. El comparador muestra los atributos que puede verificar.

## 🧪 Por qué GPT‑4.1 mini

Comparamos cuatro modelos con 15 casos de prueba del problema real: datos de las fichas, variantes ambiguas, preguntas de seguimiento, temas fuera del catálogo y un vendedor que insiste con un dato falso. El script `evaluacion.py` corre los casos y registra en MLflow los aciertos, la latencia y el costo de cada modelo (experimento `evaluacion-modelos`).

| Modelo | Aciertos | Latencia promedio | Costo por consulta |
|---|---|---|---|
| GPT‑4o mini | 13/15 | 4.7 s | $0.0020 |
| **GPT‑4.1 mini** ✅ | **15/15** | 5.1 s | **$0.0031** |
| GPT‑4.1 | 15/15 | 2.5 s | $0.0113 |
| Llama 3.3 70B | 11/15 | 1.9 s | $0.0042 |

- **Calidad:** GPT‑4.1 mini empata con GPT‑4.1 en aciertos. En una ficha técnica, un dato equivocado puede costar una venta, así que la calidad es el criterio principal.
- **Costo:** cuesta 3.6 veces menos que GPT‑4.1 con la misma precisión, unos $3 frente a $11 por cada 1,000 consultas.
- **Latencia:** unos 5 segundos por respuesta. Si se necesita más velocidad, GPT‑4.1 responde en la mitad del tiempo con un costo mayor.
- **Privacidad:** un modelo abierto permitiría procesar las fichas localmente, pero Llama 3.3 70B eligió variantes sin preguntar al vendedor y no sostuvo el dato de la ficha cuando el vendedor insistió con uno falso.
- **GPT‑4o mini** falló dos casos al entrar en ciclos de llamadas a herramientas, que el límite del agente (`ModelCallLimitMiddleware`) detuvo.

Para repetir la evaluación con los servicios levantados, ejecuta `python evaluacion.py`. Es una evaluación inicial de una sola corrida; el script permite agregar casos y repetirla.

## 📄 Licencia

Código bajo licencia [MIT](LICENSE).