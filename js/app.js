"use strict";

/* =========================================
   DIAL DE CURSOS
   Marketing en SintonIA
   Navegación y catálogo
========================================= */

const CONFIG = {
  archivoCursos: "data/cursos.json",
  archivoAjustes: "data/ajustes.json",
  cursosDestacados: 3,
  diasNuevo: 14
};

const ELEMENTOS = {
  formulario: document.getElementById("search-form"),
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
  reintentar: document.getElementById("retry-load"),
  catalogo: document.getElementById("catalogo")
};

let todosLosCursos = [];
let categoriaActiva = null;
let mostrarCatalogoCompleto = false;
let estadoCarga = "cargando";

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
  actualizarCategorias();
  await cargarCatalogo();
}

/* =========================================
   EVENTOS
========================================= */

function conectarEventos() {

  ELEMENTOS.categorias.forEach(boton => {

    boton.addEventListener("click", () => {

      ELEMENTOS.busqueda.value = "";
      actualizarBotonBusqueda();

      categoriaActiva = boton.dataset.category;
      mostrarCatalogoCompleto = true;

      actualizarCategorias();
      filtrarCursos();
      irAlCatalogo();

    });

  });

  ELEMENTOS.formulario.addEventListener("submit", evento => {

    evento.preventDefault();

    categoriaActiva = null;
    mostrarCatalogoCompleto = true;

    actualizarCategorias();
    filtrarCursos();
    irAlCatalogo();

  });

  ELEMENTOS.busqueda.addEventListener("input", () => {

    categoriaActiva = null;

    mostrarCatalogoCompleto =
      ELEMENTOS.busqueda.value.trim().length > 0;

    actualizarCategorias();
    actualizarBotonBusqueda();
    filtrarCursos();

  });

  ELEMENTOS.limpiarBusqueda.addEventListener("click", () => {

    restablecerCatalogo();
    ELEMENTOS.busqueda.focus();

  });

  ELEMENTOS.verTodos.addEventListener("click", () => {

    mostrarCatalogoCompleto = true;
    filtrarCursos();

  });

  ELEMENTOS.limpiarFiltros.addEventListener(
    "click",
    restablecerCatalogo
  );

  ELEMENTOS.reintentar.addEventListener(
    "click",
    cargarCatalogo
  );
}

/* =========================================
   CARGAR DATOS
========================================= */

async function cargarCatalogo() {

  estadoCarga = "cargando";
  mostrarEstado("cargando");

  ELEMENTOS.resultados.textContent = "Cargando cursos...";

  try {

    const [respuestaCursos, respuestaAjustes] =
      await Promise.all([

        fetch(CONFIG.archivoCursos, {
          cache: "no-cache"
        }),

        fetch(CONFIG.archivoAjustes, {
          cache: "no-cache"
        })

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

      if (!curso || typeof curso !== "object") {
        return false;
      }

      if (
        ajustes.publicar_cursos_de_prueba === false &&
        curso.es_prueba === true
      ) {
        return false;
      }

      return true;

    });

    estadoCarga = "listo";

    actualizarBotonBusqueda();
    actualizarCategorias();
    filtrarCursos();

  } catch (error) {

    estadoCarga = "error";

    console.error("Error en Dial de Cursos:", error);

    mostrarEstado("error");

    ELEMENTOS.resultados.textContent =
      "No se pudo cargar el catálogo.";

  }
}

/* =========================================
   CATEGORÍAS
========================================= */

function actualizarCategorias() {

  ELEMENTOS.categorias.forEach(boton => {

    const activo =
      boton.dataset.category === categoriaActiva;

    boton.classList.toggle("active", activo);

    boton.setAttribute(
      "aria-pressed",
      String(activo)
    );

  });
}

function restablecerCatalogo() {

  categoriaActiva = null;
  mostrarCatalogoCompleto = false;

  ELEMENTOS.busqueda.value = "";

  actualizarCategorias();
  actualizarBotonBusqueda();
  filtrarCursos();

}

/* =========================================
   ENCABEZADOS DEL CATÁLOGO
========================================= */

function actualizarEncabezado() {

  const texto = ELEMENTOS.busqueda.value.trim();

  if (texto) {

    ELEMENTOS.tituloCatalogo.textContent =
      "Resultados de búsqueda";

    return;

  }

  const titulos = {

    "Marketing digital": "Cursos de Marketing",

    "IA": "Cursos de Inteligencia artificial",

    "Sostenibilidad": "Cursos de Sostenibilidad"

  };

  if (categoriaActiva) {

    ELEMENTOS.tituloCatalogo.textContent =
      titulos[categoriaActiva] || "Cursos disponibles";

  } else {

    ELEMENTOS.tituloCatalogo.textContent =
      mostrarCatalogoCompleto
        ? "Todos los cursos"
        : "Cursos destacados";

  }
}

/* =========================================
   BUSCADOR
========================================= */

function actualizarBotonBusqueda() {

  ELEMENTOS.limpiarBusqueda.hidden =
    ELEMENTOS.busqueda.value.length === 0;

}

function normalizar(texto) {

  return String(texto ?? "")
    .toLocaleLowerCase("es")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim();

}

/* =========================================
   FILTRAR CURSOS
========================================= */

function filtrarCursos() {

  actualizarEncabezado();

  if (estadoCarga !== "listo") {
    return;
  }

  const texto = normalizar(
    ELEMENTOS.busqueda.value
  );

  const palabras = texto
    .split(/\s+/)
    .filter(Boolean);

  let resultados = todosLosCursos.filter(curso => {

    const coincideCategoria =
      !categoriaActiva ||
      normalizar(curso.tema) === normalizar(categoriaActiva);

    const contenido = normalizar([

      curso.titulo,
      curso.proveedor,
      curso.descripcion,
      curso.tema,
      nombreTema(curso.tema),
      curso.idioma,
      curso.nivel,
      curso.gratuidad,
      curso.perfil_sugerido

    ].filter(Boolean).join(" "));

    const coincideBusqueda = palabras.every(
      palabra => contenido.includes(palabra)
    );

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

  const valor = Date.parse(fecha);

  return Number.isNaN(valor) ? 0 : valor;

}

function esNuevo(fecha) {

  if (!fecha) return false;

  const valor = Date.parse(fecha);

  if (Number.isNaN(valor)) {
    return false;
  }

  const ahora = Date.now();

  const dias = Number(
    ajustes.dias_nuevo ?? CONFIG.diasNuevo
  );

  const limite = ahora - dias * 86400000;

  return valor >= limite && valor <= ahora;

}

/* =========================================
   CURSOS DESTACADOS
========================================= */

function seleccionarDestacados(cursos) {

  const seleccion = [];
  const temas = [
    "Marketing digital",
    "IA",
    "Sostenibilidad"
  ];

  temas.forEach(tema => {

    const curso = cursos.find(item =>

      normalizar(item.tema) === normalizar(tema)

    );

    if (curso && !seleccion.includes(curso)) {

      seleccion.push(curso);

    }

  });

  for (const curso of cursos) {

    if (seleccion.length >= CONFIG.cursosDestacados) {
      break;
    }

    if (!seleccion.includes(curso)) {

      seleccion.push(curso);

    }

  }

  return seleccion.slice(0, CONFIG.cursosDestacados);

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
    return;

  }

  const mostrarTodos =
    mostrarCatalogoCompleto ||
    Boolean(categoriaActiva) ||
    ELEMENTOS.busqueda.value.trim().length > 0;

  const cursosVisibles = mostrarTodos
    ? cursos
    : seleccionarDestacados(cursos);

  cursosVisibles.forEach(curso => {

    ELEMENTOS.cursos.appendChild(
      crearFicha(curso)
    );

  });

  ELEMENTOS.avisoPruebas.hidden =
    !cursosVisibles.some(curso => curso.es_prueba === true);

  ELEMENTOS.verTodos.hidden =
    mostrarTodos ||
    cantidad <= cursosVisibles.length;

  if (!mostrarTodos && cantidad > cursosVisibles.length) {

    ELEMENTOS.resultados.textContent =
      "Mostrando " +
      cursosVisibles.length +
      " de " +
      cantidad +
      " cursos";

  }
}

/* =========================================
   CREACIÓN DE TARJETAS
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
    curso.titulo || "Curso sin título"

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

      crearElemento(
        "span",
        "meta-item",
        valor
      )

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

        : "Confirma las condiciones en la plataforma de origen."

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

    tarjeta.appendChild(
      crearEnlaceCurso(curso.url)
    );

  }

  return tarjeta;

}

/* =========================================
   ENLACES
========================================= */

function crearEnlaceCurso(url) {

  try {

    const direccion = new URL(url);

    if (!["https:", "http:"].includes(direccion.protocol)) {

      throw new Error("Protocolo no permitido.");

    }

    const enlace = document.createElement("a");

    enlace.className = "course-link";
    enlace.textContent = "Consultar curso →";
    enlace.href = direccion.href;
    enlace.target = "_blank";
    enlace.rel = "noopener noreferrer";

    return enlace;

  } catch (error) {

    return crearElemento(

      "span",
      "course-link",
      "Enlace pendiente de revisión"

    );

  }
}

/* =========================================
   NOMBRES DE CATEGORÍAS
========================================= */

function nombreTema(tema) {

  const nombres = {

    "IA": "Inteligencia artificial",

    "Marketing digital": "Marketing",

    "Sostenibilidad": "Sostenibilidad"

  };

  return nombres[tema] || tema || "Otros";

}

/* =========================================
   ELEMENTOS HTML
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
   DESPLAZAMIENTO AL CATÁLOGO
========================================= */

function irAlCatalogo() {

  const reducirMovimiento = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
  ).matches;

  ELEMENTOS.catalogo.scrollIntoView({

    behavior: reducirMovimiento ? "instant" : "smooth",

    block: "start"

  });

}

/* =========================================
   ESTADOS DE INTERFAZ
========================================= */

function mostrarEstado(estado) {

  ELEMENTOS.cursos.hidden = estado !== "resultados";
  ELEMENTOS.vacio.hidden = estado !== "vacio";
  ELEMENTOS.error.hidden = estado !== "error";
  ELEMENTOS.verTodos.hidden = true;
  ELEMENTOS.avisoPruebas.hidden = true;

  if (estado === "cargando") {

    ELEMENTOS.cursos.hidden = false;

    ELEMENTOS.cursos.replaceChildren(

      crearElemento(

        "div",
        "loading-message",
        "Cargando catálogo..."

      )

    );

  }
}
