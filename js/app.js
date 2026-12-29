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
  diasNuevo: 7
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
  catalogo: document.getElementById("catalogo"),
  filtroIdioma: document.getElementById("filter-language"),
  filtroNivel: document.getElementById("filter-level"),
  filtroCertificado: document.getElementById("filter-certificate"),
  quitarFiltros: document.getElementById("clear-filters")
};

let todosLosCursos = [];
let categoriaActiva = null;
let mostrarCatalogoCompleto = false;
let estadoCarga = "cargando";

let ajustes = {
  dias_nuevo: CONFIG.diasNuevo,
  publicar_cursos_de_prueba: true
};

let esperaBusqueda = null;

document.addEventListener("DOMContentLoaded", iniciar);

// Envía un evento a Google Analytics. Si está bloqueado, no pasa nada.
function medir(evento, datos = {}) {
  if (typeof window.gtag === "function") {
    window.gtag("event", evento, datos);
  }
}

// Registra lo que se busca cuando la persona deja de escribir.
function medirBusqueda() {
  clearTimeout(esperaBusqueda);

  esperaBusqueda = setTimeout(() => {
    const texto = ELEMENTOS.busqueda.value.trim();

    if (texto.length < 3) return;

    medir("search", {
      search_term: texto,
      resultados: ultimaCantidad
    });
  }, 1500);
}

let ultimaCantidad = 0;

// Permite llegar con un tema o una búsqueda ya aplicados:
// ?tema=marketing | ia | sostenibilidad   ·   ?buscar=texto
function leerDireccion() {
  const parametros = new URLSearchParams(window.location.search);

  const temas = {
    marketing: "Marketing digital",
    ia: "IA",
    sostenibilidad: "Sostenibilidad"
  };

  const tema = temas[normalizar(parametros.get("tema"))];
  const texto = (parametros.get("buscar") || "").trim().slice(0, 120);

  if (texto) {
    ELEMENTOS.busqueda.value = texto;
  } else if (tema) {
    categoriaActiva = tema;
  } else {
    return false;
  }

  mostrarCatalogoCompleto = true;
  return true;
}

async function iniciar() {
  conectarEventos();
  const llegadaDirecta = leerDireccion();
  actualizarCategorias();
  await cargarCatalogo();

  if (llegadaDirecta) {
    irAlCatalogo();
  }
}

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
      medir("elegir_categoria", { categoria: nombreTema(categoriaActiva) });
    });
  });

  [
    ["idioma", ELEMENTOS.filtroIdioma],
    ["nivel", ELEMENTOS.filtroNivel],
    ["certificado", ELEMENTOS.filtroCertificado]
  ].forEach(([nombre, control]) => {
    control.addEventListener("change", () => {
      mostrarCatalogoCompleto = true;
      filtrarCursos();
      medir("usar_filtro", {
        filtro: nombre,
        valor: control.type === "checkbox"
          ? String(control.checked)
          : control.value || "todos"
      });
    });
  });

  ELEMENTOS.quitarFiltros.addEventListener("click", () => {
    limpiarFiltros();
    filtrarCursos();
  });

  document.querySelectorAll("[data-evento]").forEach(enlace => {
    enlace.addEventListener("click", () => medir(enlace.dataset.evento));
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
    medirBusqueda();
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
    "click", restablecerCatalogo
  );

  ELEMENTOS.reintentar.addEventListener(
    "click", cargarCatalogo
  );
}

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
      throw new Error(
        "La estructura del catálogo no es válida."
      );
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

    // Compatibilidad entre el catálogo y el botón IA.
    todosLosCursos = todosLosCursos.map(curso => ({
      ...curso,
      tema: normalizar(curso.tema) === "inteligencia artificial"
        ? "IA"
        : curso.tema
    }));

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

function hayFiltros() {
  return Boolean(
    ELEMENTOS.filtroIdioma.value ||
    ELEMENTOS.filtroNivel.value ||
    ELEMENTOS.filtroCertificado.checked
  );
}

function limpiarFiltros() {
  ELEMENTOS.filtroIdioma.value = "";
  ELEMENTOS.filtroNivel.value = "";
  ELEMENTOS.filtroCertificado.checked = false;
}

// Las plataformas nombran el nivel de formas distintas.
function nombreNivel(nivel) {
  return ["principiante", "beginner", "basico"].includes(normalizar(nivel))
    ? "Inicial"
    : nivel;
}

function cumpleFiltros(curso) {
  const nivel = normalizar(nombreNivel(curso.nivel));
  const idioma = ELEMENTOS.filtroIdioma.value;
  const nivelElegido = ELEMENTOS.filtroNivel.value;

  return (
    (!idioma || normalizar(curso.idioma).includes(idioma)) &&
    (!nivelElegido ||
      nivel === nivelElegido || nivel === "todos los niveles") &&
    (!ELEMENTOS.filtroCertificado.checked ||
      normalizar(curso.gratuidad).startsWith("gratis con"))
  );
}

function restablecerCatalogo() {
  limpiarFiltros();
  categoriaActiva = null;
  mostrarCatalogoCompleto = false;
  ELEMENTOS.busqueda.value = "";

  actualizarCategorias();
  actualizarBotonBusqueda();
  filtrarCursos();
}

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
      curso.subcategoria,
      curso.idioma,
      nombreNivel(curso.nivel),
      curso.gratuidad,
      curso.perfil_sugerido
    ].filter(Boolean).join(" "));

    const coincideBusqueda = palabras.every(
      palabra => contenido.includes(palabra)
    );

    return coincideCategoria && coincideBusqueda && cumpleFiltros(curso);
  });

  resultados.sort((a, b) => {
    return fechaNumero(b.fecha_incorporacion) -
           fechaNumero(a.fecha_incorporacion);
  });

  mostrarCursos(resultados);
}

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

// Los destacados priorizan cursos en español y de nivel inicial.
// A igual puntaje se mantiene el orden recibido: el más reciente primero.
function puntajeDestacado(curso) {
  const enEspanol = normalizar(curso.idioma).startsWith("espanol");

  const nivelAccesible = [
    "inicial", "principiante", "todos los niveles"
  ].includes(normalizar(curso.nivel));

  return (enEspanol ? 2 : 0) + (nivelAccesible ? 1 : 0);
}

function seleccionarDestacados(lista) {
  const cursos = [...lista].sort(
    (a, b) => puntajeDestacado(b) - puntajeDestacado(a)
  );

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

function mostrarCursos(cursos) {
  ELEMENTOS.cursos.replaceChildren();

  mostrarEstado("resultados");

  const cantidad = cursos.length;
  ultimaCantidad = cantidad;
  ELEMENTOS.quitarFiltros.hidden = !hayFiltros();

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
    hayFiltros() ||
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
    nombreNivel(curso.nivel),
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
      crearEnlaceCurso(curso)
    );
  }

  return tarjeta;
}

function crearEnlaceCurso(curso) {
  try {
    const direccion = new URL(curso.url);

    if (!["https:", "http:"].includes(direccion.protocol)) {
      throw new Error("Protocolo no permitido.");
    }

    const enlace = document.createElement("a");
    enlace.className = "course-link";
    enlace.textContent = "Consultar curso →";
    enlace.href = direccion.href;
    enlace.target = "_blank";
    enlace.rel = "noopener noreferrer";

    enlace.addEventListener("click", () => medir("abrir_curso", {
      curso: curso.titulo,
      proveedor: curso.proveedor,
      categoria: nombreTema(curso.tema)
    }));

    return enlace;

  } catch (error) {
    return crearElemento(
      "span",
      "course-link",
      "Enlace pendiente de revisión"
    );
  }
}

function nombreTema(tema) {
  const nombres = {
    "IA": "Inteligencia artificial",
    "Marketing digital": "Marketing",
    "Sostenibilidad": "Sostenibilidad"
  };

  return nombres[tema] || tema || "Otros";
}

function crearElemento(etiqueta, clase, texto) {
  const elemento = document.createElement(etiqueta);

  if (clase) {
    elemento.className = clase;
  }

  elemento.textContent = texto ?? "";

  return elemento;
}

function irAlCatalogo() {
  const reducirMovimiento = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
  ).matches;

  ELEMENTOS.catalogo.scrollIntoView({
    behavior: reducirMovimiento ? "instant" : "smooth",
    block: "start"
  });
}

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
