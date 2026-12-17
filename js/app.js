"use strict";

/* =========================================
   DIAL DE CURSOS
   Navegación y catálogo
   Marketing en SintonIA
   ========================================= */

const CONFIG = {
  archivoCursos: "data/cursos.json",
  archivoAjustes: "data/ajustes.json",
  cursosDestacados: 3,
  diasNuevo: 14,
  categoriaInicial: "Marketing digital"
};

const ELEMENTOS = {
  busqueda: document.getElementById("search-input"),
  limpiarBusqueda: document.getElementById("clear-search"),
  categorias: document.querySelectorAll(".category-button"),
  tituloCatalogo: document.getElementById("catalog-title"),
  descripcionCatalogo: document.getElementById("catalog-description"),
  etiquetaCatalogo: document.getElementById("catalog-eyebrow"),
  resultados: document.getElementById("results-count"),
  cursos: document.getElementById("courses-grid"),
  avisoPruebas: document.getElementById("demo-notice"),
  vacio: document.getElementById("empty-state"),
  error: document.getElementById("error-state"),
  verTodos: document.getElementById("show-all"),
  limpiarFiltros: document.getElementById("reset-filters"),
  reintentar: document.getElementById("retry-load")
};

let todosLosCursos = [];
let categoriaActiva = CONFIG.categoriaInicial;
let mostrarCatalogoCompleto = false;
let ajustes = {
  dias_nuevo: CONFIG.diasNuevo,
  publicar_cursos_de_prueba: true
};

/* =========================================
   INICIO
========================================= */

document.addEventListener("DOMContentLoaded", iniciar);

async function iniciar() {
  conectarEventos();
  seleccionarCategoria(CONFIG.categoriaInicial);
  await cargarCatalogo();
}

/* =========================================
   EVENTOS
========================================= */

function conectarEventos() {

  ELEMENTOS.busqueda.addEventListener("input", () => {
    mostrarCatalogoCompleto = true;
    actualizarBotonBusqueda();
    filtrarCursos();
  });

  ELEMENTOS.limpiarBusqueda.addEventListener("click", () => {
    ELEMENTOS.busqueda.value = "";
    mostrarCatalogoCompleto = false;
    actualizarBotonBusqueda();
    filtrarCursos();
    ELEMENTOS.busqueda.focus();
  });

  ELEMENTOS.categorias.forEach(boton => {
    boton.addEventListener("click", () => {
      seleccionarCategoria(boton.dataset.category);
    });
  });

  ELEMENTOS.verTodos.addEventListener("click", () => {
    mostrarCatalogoCompleto = true;
    filtrarCursos();
  });

  ELEMENTOS.limpiarFiltros.addEventListener("click", () => {
    ELEMENTOS.busqueda.value = "";
    mostrarCatalogoCompleto = false;
    actualizarBotonBusqueda();
    seleccionarCategoria(CONFIG.categoriaInicial);
  });

  ELEMENTOS.reintentar.addEventListener("click", cargarCatalogo);
}

/* =========================================
   CARGA DE DATOS
========================================= */

async function cargarCatalogo() {

  mostrarEstado("cargando");

  try {

    const [respuestaCursos, respuestaAjustes] = await Promise.all([
      fetch(CONFIG.archivoCursos + "?v=" + Date.now()),
      fetch(CONFIG.archivoAjustes + "?v=" + Date.now())
    ]);

    if (!respuestaCursos.ok) {
      throw new Error("No se pudo cargar cursos.json");
    }

    if (!respuestaAjustes.ok) {
      throw new Error("No se pudo cargar ajustes.json");
    }

    const datos = await respuestaCursos.json();
    const datosAjustes = await respuestaAjustes.json();

    if (!Array.isArray(datos.cursos)) {
      throw new Error("La estructura del catálogo no es válida.");
    }

    ajustes = {
      ...ajustes,
      ...datosAjustes
    };

    todosLosCursos = datos.cursos.filter(curso => {

      if (
        ajustes.publicar_cursos_de_prueba === false &&
        curso.es_prueba === true
      ) {
        return false;
      }

      return true;
    });

    actualizarAvisoPruebas();
    actualizarBotonBusqueda();
    actualizarEncabezado();
    filtrarCursos();

  } catch (error) {

    console.error("Error en Dial de Cursos:", error);

    mostrarEstado("error");

    ELEMENTOS.resultados.textContent =
      "No se pudo cargar el catálogo.";
  }
}

/* =========================================
   SELECCIÓN DE CATEGORÍAS
========================================= */

function seleccionarCategoria(categoria) {

  categoriaActiva = categoria;
  mostrarCatalogoCompleto = false;

  ELEMENTOS.categorias.forEach(boton => {

    const activo = boton.dataset.category === categoria;

    boton.classList.toggle("active", activo);

    boton.setAttribute(
      "aria-pressed",
      String(activo)
    );

  });

  actualizarEncabezado();

  if (todosLosCursos.length > 0) {
    filtrarCursos();
  }
}

/* =========================================
   ENCABEZADOS POR CATEGORÍA
========================================= */

function actualizarEncabezado() {

  const encabezados = {

    "Marketing digital": {
      etiqueta: "MARKETING",
      titulo: "Aprende a conectar mejor.",
      descripcion: "Estrategia, comunicación y marketing digital."
    },

    "IA": {
      etiqueta: "INTELIGENCIA ARTIFICIAL",
      titulo: "La inteligencia artificial en acción.",
      descripcion: "Herramientas y conocimientos para la nueva era digital."
    },

    "Sostenibilidad": {
      etiqueta: "SOSTENIBILIDAD",
      titulo: "Aprende a generar impacto.",
      descripcion: "Conocimientos para un desarrollo más sostenible."
    }

  };

  const contenido = encabezados[categoriaActiva];

  if (!contenido) return;

  ELEMENTOS.etiquetaCatalogo.textContent = contenido.etiqueta;
  ELEMENTOS.tituloCatalogo.textContent = contenido.titulo;
  ELEMENTOS.descripcionCatalogo.textContent = contenido.descripcion;
}

/* =========================================
   AVISO DE DEMOSTRACIÓN
========================================= */

function actualizarAvisoPruebas() {

  const existenPruebas = todosLosCursos.some(
    curso => curso.es_prueba === true
  );

  ELEMENTOS.avisoPruebas.hidden = !existenPruebas;
}

/* =========================================
   BUSCADOR
========================================= */

function actualizarBotonBusqueda() {

  ELEMENTOS.limpiarBusqueda.hidden =
    ELEMENTOS.busqueda.value.length === 0;
}

function normalizar(texto) {

  return String(texto || "")
    .toLocaleLowerCase("es")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim();
}

/* =========================================
   FILTRADO
========================================= */

function filtrarCursos() {

  const texto = normalizar(ELEMENTOS.busqueda.value);

  let resultados = todosLosCursos.filter(curso => {

    const coincideCategoria =
      curso.tema === categoriaActiva;

    const contenido = normalizar([
      curso.titulo,
      curso.proveedor,
      curso.descripcion,
      curso.tema,
      curso.idioma,
      curso.nivel,
      curso.gratuidad,
      curso.perfil_sugerido
    ].filter(Boolean).join(" "));

    const coincideBusqueda =
      !texto || contenido.includes(texto);

    return coincideCategoria && coincideBusqueda;
  });

  resultados.sort((a, b) => {

    return fechaNumero(b.fecha_incorporacion) -
           fechaNumero(a.fecha_incorporacion);

  });

  mostrarCursos(resultados);
}

/* =========================================
   FECHAS
========================================= */

function fechaNumero(fecha) {

  if (!fecha) return 0;

  const valor = new Date(
    fecha + "T00:00:00Z"
  ).getTime();

  return Number.isNaN(valor) ? 0 : valor;
}

function esNuevo(fecha) {

  if (!fecha) return false;

  const fechaCurso = new Date(
    fecha + "T00:00:00Z"
  );

  if (Number.isNaN(fechaCurso.getTime())) {
    return false;
  }

  const ahora = new Date();
  const limite = new Date(ahora);

  limite.setUTCDate(
    limite.getUTCDate() -
    (ajustes.dias_nuevo || CONFIG.diasNuevo)
  );

  return fechaCurso >= limite && fechaCurso <= ahora;
}

/* =========================================
   MOSTRAR RESULTADOS
========================================= */

function mostrarCursos(cursos) {

  ELEMENTOS.cursos.replaceChildren();

  mostrarEstado("resultados");

  const cantidad = cursos.length;

  ELEMENTOS.resultados.textContent =
    cantidad === 1
      ? "1 curso disponible"
      : cantidad + " cursos disponibles";

  if (cantidad === 0) {

    mostrarEstado("vacio");
    ELEMENTOS.verTodos.hidden = true;

    return;
  }

  const mostrarTodos =
    mostrarCatalogoCompleto ||
    ELEMENTOS.busqueda.value.trim().length > 0;

  const cursosVisibles = mostrarTodos
    ? cursos
    : cursos.slice(0, CONFIG.cursosDestacados);

  cursosVisibles.forEach(curso => {

    ELEMENTOS.cursos.appendChild(
      crearFicha(curso)
    );

  });

  ELEMENTOS.verTodos.hidden =
    mostrarTodos ||
    cantidad <= CONFIG.cursosDestacados;

  if (!mostrarTodos && cantidad > CONFIG.cursosDestacados) {

    ELEMENTOS.resultados.textContent =
      "Mostrando " +
      cursosVisibles.length +
      " de " +
      cantidad +
      " cursos";

  }
}

/* =========================================
   CREACIÓN DE FICHAS
========================================= */

function crearFicha(curso) {

  const tarjeta = document.createElement("article");
  tarjeta.className = "course-card";

  const cabecera = document.createElement("div");
  cabecera.className = "card-top";

  cabecera.appendChild(
    crearElemento(
      "span",
      "topic-tag",
      nombreTema(curso.tema)
    )
  );

  if (curso.es_prueba === true) {

    cabecera.appendChild(
      crearElemento("span", "demo-tag", "PRUEBA")
    );

  } else if (esNuevo(curso.fecha_incorporacion)) {

    cabecera.appendChild(
      crearElemento("span", "new-tag", "NUEVO")
    );

  }

  const titulo = crearElemento(
    "h3",
    "",
    curso.titulo
  );

  const proveedor = crearElemento(
    "p",
    "course-provider",
    curso.proveedor || "Proveedor no especificado"
  );

  const descripcion = crearElemento(
    "p",
    "course-description",
    curso.descripcion || "Información no disponible."
  );

  const metadatos = document.createElement("div");
  metadatos.className = "course-meta";

  [
    curso.nivel,
    curso.idioma,
    curso.duracion
  ].filter(Boolean).forEach(valor => {

    metadatos.appendChild(
      crearElemento("span", "meta-item", valor)
    );

  });

  const gratuidad = document.createElement("div");
  gratuidad.className = "course-free";

  gratuidad.appendChild(
    crearElemento(
      "strong",
      "",
      curso.gratuidad || "Gratuidad pendiente"
    )
  );

  gratuidad.appendChild(
    crearElemento(
      "span",
      "",
      curso.vence_el
        ? "Vigencia indicada hasta: " + curso.vence_el
        : "Consulta las condiciones en la plataforma de origen."
    )
  );

  tarjeta.append(
    cabecera,
    titulo,
    proveedor,
    descripcion,
    metadatos,
    gratuidad
  );

  if (curso.es_prueba === true) {

    tarjeta.appendChild(
      crearElemento(
        "span",
        "course-link",
        "Curso de demostración"
      )
    );

  } else {

    const enlace = crearEnlaceCurso(curso.url);

    tarjeta.appendChild(enlace);
  }

  return tarjeta;
}

/* =========================================
   ENLACES SEGUROS
========================================= */

function crearEnlaceCurso(url) {

  const enlace = document.createElement("a");

  enlace.className = "course-link";
  enlace.textContent = "Consultar curso →";

  try {

    const direccion = new URL(url);

    if (
      !["https:", "http:"].includes(direccion.protocol)
    ) {
      throw new Error("Protocolo no permitido.");
    }

    enlace.href = direccion.href;
    enlace.target = "_blank";
    enlace.rel = "noopener noreferrer";

  } catch (error) {

    enlace.removeAttribute("href");
    enlace.textContent = "Enlace pendiente de revisión";
    enlace.setAttribute("aria-disabled", "true");

  }

  return enlace;
}

/* =========================================
   NOMBRES DE CATEGORÍAS
========================================= */

function nombreTema(tema) {

  const nombres = {
    "IA": "INTELIGENCIA ARTIFICIAL",
    "Marketing digital": "MARKETING",
    "Sostenibilidad": "SOSTENIBILIDAD"
  };

  return nombres[tema] || tema || "OTROS";
}

/* =========================================
   CREACIÓN DE ELEMENTOS HTML
========================================= */

function crearElemento(etiqueta, clase, texto) {

  const elemento = document.createElement(etiqueta);

  if (clase) {
    elemento.className = clase;
  }

  elemento.textContent = texto ?? "";

  return elemento;
}

/* =========================================
   ESTADOS DE INTERFAZ
========================================= */

function mostrarEstado(estado) {

  ELEMENTOS.cursos.hidden = estado !== "resultados";
  ELEMENTOS.vacio.hidden = estado !== "vacio";
  ELEMENTOS.error.hidden = estado !== "error";

  if (estado === "cargando") {

    ELEMENTOS.cursos.hidden = false;

    ELEMENTOS.cursos.replaceChildren(
      crearElemento(
        "div",
        "loading-message",
        "Cargando catálogo..."
      )
    );

    ELEMENTOS.vacio.hidden = true;
    ELEMENTOS.error.hidden = true;
  }
}
