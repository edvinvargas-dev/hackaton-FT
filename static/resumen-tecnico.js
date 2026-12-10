const LIMITE_BLOQUES = 24;
const TITULO_GENERAL = "Consulta de fichas técnicas";

function elemento(etiqueta, texto, clase) {
  const nodo = document.createElement(etiqueta);
  if (texto) nodo.textContent = texto;
  if (clase) nodo.className = clase;
  return nodo;
}

function textoDeRespuesta(texto) {
  return texto.replace(/\*\*([^*\n]+)\*\*/g, "$1")
    .replace(/^[ \t]*(?:📄[ \t]*)?Ficha completa:[ \t]*(?:https?:\/\/[^\s]+|\/fichas\/[^\s]+)[ \t]*$/gim, "")
    .trim();
}

function agruparFuentes(seleccion) {
  const grupos = new Map();
  for (const { fuentes } of seleccion) {
    for (const fuente of fuentes) {
      if (!grupos.has(fuente.producto)) grupos.set(fuente.producto, new Map());
      grupos.get(fuente.producto).set(fuente.pagina ?? 0, fuente.url_pdf);
    }
  }
  return Array.from(grupos, ([producto, enlaces]) => {
    if (enlaces.size > 1) enlaces.delete(0);
    const paginas = Array.from(enlaces.keys()).sort((a, b) => a - b);
    return { producto, enlaces, paginas };
  });
}

function tablaDeResumen({ columnas, filas }) {
  const tabla = elemento("table", "", "resumen-tabla");
  const encabezado = tabla.createTHead().insertRow();
  for (const columna of ["Atributo", ...columnas]) {
    const celda = elemento("th", columna);
    celda.scope = "col";
    encabezado.append(celda);
  }
  const cuerpo = tabla.createTBody();
  for (const [atributo, ...valores] of filas) {
    const fila = cuerpo.insertRow();
    const celda = elemento("th", atributo);
    celda.scope = "row";
    fila.append(celda, ...valores.map(valor => elemento("td", valor)));
  }
  return tabla;
}

function textoParaWhatsApp({ titulo, bloques, fuentes }) {
  const saludo = `Hola, le comparto el resumen técnico «${titulo}».`;
  const partes = bloques.map(bloque => {
    if (bloque.tipo !== "comparacion") return [bloque.titulo, bloque.pregunta, bloque.texto].filter(Boolean).join("\n");
    const filas = bloque.filas.map(([atributo, ...valores]) => {
      const detalle = valores.map((valor, i) => `${bloque.columnas[i]}: ${valor.replace(/\n/g, " · ")}`);
      return `${atributo}\n${detalle.join("\n")}`;
    });
    return [bloque.titulo, ...filas].join("\n\n");
  });
  if (fuentes.length) partes.push("Referencias\n" + fuentes.join("\n"));
  const completo = [saludo, ...partes].join("\n\n");
  return encodeURIComponent(completo).length <= 4000 ? completo : saludo + " Le adjunto el PDF con los detalles.";
}

export function iniciarResumenTecnico({ botonFicha, enlaceFicha }) {
  const panel = document.getElementById("panel-resumen");
  const botonAbrir = document.getElementById("abrir-resumen");
  const botonCerrar = document.getElementById("cerrar-resumen");
  const botonTitulo = document.getElementById("editar-titulo-resumen");
  const campoTitulo = document.getElementById("titulo-resumen-personalizado");
  const cantidad = document.getElementById("resumen-cantidad");
  const papel = document.getElementById("resumen-papel");
  const vacio = document.getElementById("resumen-vacio");
  const pie = document.getElementById("resumen-pie");
  const estado = document.getElementById("resumen-estado");
  const botonDescargar = document.getElementById("descargar-resumen");
  const botonVerPdf = document.getElementById("ver-pdf-resumen");
  const compartir = document.getElementById("compartir-resumen");
  const dialogo = document.getElementById("dialogo-pdf-resumen");
  const marco = document.getElementById("marco-pdf-resumen");
  const marcoDescarga = document.getElementById("marco-descarga-resumen");
  const formularioPdf = document.getElementById("formulario-pdf-resumen");
  const seleccion = [];

  function mostrarPanel(abierto) {
    panel.hidden = !abierto;
    botonAbrir.setAttribute("aria-expanded", String(abierto));
  }

  function datosDelDocumento() {
    const grupos = agruparFuentes(seleccion);
    const tituloAutomatico = grupos.length === 1 ? grupos[0].producto : TITULO_GENERAL;
    return {
      titulo: campoTitulo.value.trim() || tituloAutomatico,
      bloques: seleccion.map(({ bloque, incluirPregunta }) => ({ ...bloque, pregunta: incluirPregunta ? bloque.pregunta : undefined })),
      fuentes: grupos.map(({ producto, paginas }) => {
        if (paginas[0] === 0) return `${producto} · Ficha completa`;
        return `${producto} · ${paginas.length === 1 ? "pág." : "págs."} ${paginas.join(", ")}`;
      }),
    };
  }

  function mostrarReferencias() {
    const grupos = agruparFuentes(seleccion);
    if (!grupos.length) return;
    const referencias = elemento("section", "", "resumen-referencias");
    const lista = elemento("ul");
    for (const { producto, enlaces, paginas } of grupos) {
      const item = elemento("li", producto);
      item.append(" · ");
      paginas.forEach((pagina, i) => {
        if (i) item.append(", ");
        item.append(enlaceFicha(enlaces.get(pagina), pagina ? `pág. ${pagina}` : "Ficha completa"));
      });
      lista.append(item);
    }
    referencias.append(elemento("h4", "Referencias"), lista);
    papel.append(referencias);
  }

  function cambiarSeleccion(entrada) {
    const indice = seleccion.indexOf(entrada);
    if (indice >= 0) {
      seleccion.splice(indice, 1);
      entrada.boton.textContent = entrada.etiqueta;
      entrada.boton.setAttribute("aria-pressed", "false");
      if (!seleccion.length) {
        campoTitulo.value = "";
        campoTitulo.parentElement.hidden = true;
        botonTitulo.setAttribute("aria-expanded", "false");
      }
    } else {
      if (seleccion.length >= LIMITE_BLOQUES) {
        mostrarPanel(true);
        estado.textContent = "El resumen admite hasta 24 elementos. Quita uno para agregar otro.";
        return;
      }
      seleccion.push(entrada);
      entrada.boton.textContent = "En el resumen";
      entrada.boton.setAttribute("aria-pressed", "true");
      mostrarPanel(true);
    }
    pintar();
  }

  function opcionesDelBloque(entrada, indice) {
    const opciones = elemento("div", "", "resumen-opciones");
    const mover = (salto, etiqueta) => {
      const control = botonFicha(etiqueta, () => {
        const destino = indice + salto;
        seleccion.splice(indice, 1);
        seleccion.splice(destino, 0, entrada);
        pintar();
        papel.querySelectorAll(".resumen-opciones")[destino].querySelector("button").focus();
      });
      control.disabled = indice + salto < 0 || indice + salto >= seleccion.length;
      return control;
    };
    const verOrigen = botonFicha("Ver en el chat", () => {
      if (window.matchMedia("(max-width: 1120px)").matches) mostrarPanel(false);
      entrada.origen.tabIndex = -1;
      entrada.origen.focus({ preventScroll: true });
      entrada.origen.scrollIntoView({ block: "nearest" });
    });
    const quitar = botonFicha("Quitar", () => {
      cambiarSeleccion(entrada);
      botonCerrar.focus();
    });
    opciones.append(verOrigen, mover(-1, "Subir"), mover(1, "Bajar"), quitar);
    if (entrada.bloque.pregunta) {
      const etiqueta = elemento("label", "", "resumen-incluir-pregunta");
      const casilla = elemento("input");
      casilla.type = "checkbox";
      casilla.checked = Boolean(entrada.incluirPregunta);
      casilla.addEventListener("change", () => {
        entrada.incluirPregunta = casilla.checked;
        pintar();
        papel.querySelectorAll(".resumen-opciones")[indice].querySelector("input").focus();
      });
      etiqueta.append(casilla, "Incluir pregunta");
      opciones.append(etiqueta);
    }
    return opciones;
  }

  function pintar() {
    const documento = datosDelDocumento();
    const total = seleccion.length;
    estado.textContent = "";
    cantidad.textContent = total === 1 ? "1 elemento seleccionado" : `${total} elementos seleccionados`;
    botonAbrir.hidden = false;
    botonAbrir.textContent = total ? `Resumen (${total})` : "Resumen";
    botonTitulo.hidden = !total;
    pie.hidden = !total;
    vacio.hidden = Boolean(total);
    papel.hidden = !total;
    if (!total) {
      papel.replaceChildren();
      return;
    }
    papel.replaceChildren(elemento("div", "Resumen técnico", "resumen-marca"), elemento("h3", documento.titulo));
    documento.bloques.forEach((bloque, indice) => {
      const seccion = elemento("section", "", "resumen-bloque");
      seccion.append(elemento("h4", bloque.titulo));
      if (bloque.pregunta) seccion.append(elemento("p", bloque.pregunta, "resumen-pregunta"));
      seccion.append(bloque.tipo === "comparacion" ? tablaDeResumen(bloque) : elemento("p", bloque.texto));
      seccion.append(opcionesDelBloque(seleccion[indice], indice));
      papel.append(seccion);
    });
    mostrarReferencias();
    compartir.href = "https://wa.me/?text=" + encodeURIComponent(textoParaWhatsApp(documento));
  }

  function usarPdf(abrir) {
    if (!seleccion.length) return;
    estado.textContent = "";
    formularioPdf.elements.namedItem("datos").value = JSON.stringify(datosDelDocumento());
    formularioPdf.elements.namedItem("modo").value = abrir ? "inline" : "attachment";
    formularioPdf.target = abrir ? marco.name : marcoDescarga.name;
    if (abrir) dialogo.showModal();
    formularioPdf.submit();
  }

  botonAbrir.addEventListener("click", () => {
    mostrarPanel(panel.hidden);
    if (!panel.hidden) botonCerrar.focus();
  });
  botonCerrar.addEventListener("click", () => {
    mostrarPanel(false);
    botonAbrir.focus();
  });
  botonTitulo.addEventListener("click", () => {
    const abrir = campoTitulo.parentElement.hidden;
    campoTitulo.parentElement.hidden = !abrir;
    botonTitulo.setAttribute("aria-expanded", String(abrir));
    if (abrir) {
      campoTitulo.placeholder = datosDelDocumento().titulo;
      campoTitulo.focus();
    }
  });
  campoTitulo.addEventListener("input", pintar);
  botonDescargar.addEventListener("click", () => usarPdf(false));
  botonVerPdf.addEventListener("click", () => usarPdf(true));
  marcoDescarga.addEventListener("load", () => {
    const error = marcoDescarga.contentDocument?.querySelector("[data-error-pdf]");
    if (error) estado.textContent = error.textContent;
  });
  dialogo.addEventListener("close", () => { marco.src = "about:blank"; });

  function accionAgregar(bloque, fuentes, origen, etiqueta = "Agregar al resumen") {
    const entrada = { bloque, fuentes, origen, etiqueta };
    entrada.boton = botonFicha(etiqueta, () => cambiarSeleccion(entrada), "nueva agregar-resumen");
    entrada.boton.setAttribute("aria-pressed", "false");
    return entrada.boton;
  }

  return {
    respuesta(texto, pregunta, fuentes, origen) {
      const contenido = textoDeRespuesta(texto);
      if (!contenido) return null;
      const productos = new Set(fuentes.map(fuente => fuente.producto));
      const titulo = productos.size === 1 ? productos.values().next().value : "Respuesta técnica";
      return accionAgregar({ tipo: "respuesta", titulo, texto: contenido, pregunta }, fuentes, origen);
    },
    evidencia(fuente, origen) {
      return accionAgregar({ tipo: "evidencia", titulo: fuente.producto, texto: fuente.extracto }, [fuente], origen, "Agregar cita");
    },
    comparacion(fichas, origen) {
      const columnas = fichas.map(ficha => ficha.producto);
      const filas = fichas[0].campos.map((campo, indice) => [campo.titulo, ...fichas.map(ficha => {
        const datos = ficha.campos[indice].datos;
        return datos.map(dato => dato.valor).join("\n") || "Sin dato verificado";
      })]);
      const fuentes = fichas.flatMap(ficha => ficha.campos.flatMap(campo => campo.datos.map(dato => dato.fuente)));
      return accionAgregar({ tipo: "comparacion", titulo: "Comparación de fichas", columnas, filas }, fuentes, origen);
    },
  };
}
