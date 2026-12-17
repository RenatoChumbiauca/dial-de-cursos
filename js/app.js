
"use strict";

/* =========================================
   DIAL DE CURSOS
   Aplicación principal
   ========================================= */

const CONFIG = {
  archivoCursos: "data/cursos.json",
  archivoAjustes: "data/ajustes.json",
  diasNuevo: 14
};

const ELEMENTOS = {
  busqueda: document.getElementById("search-input"),
  limpiarBusqueda: document.getElementById("clear-search"),
  tema: document.getElementById("filter-topic"),
  idioma: document.getElementById("filter-language"),
  nivel: document.getElementById("filter-level"),
  gratuidad: document.getElementById("filter-free"),
  perfil: document.getElementById("filter-profile"),
  proveedor: document.getElementById("filter-provider"),
  orden: document.getElementById("sort-courses"),
  resultados: document.getElementById("results-count"),
  cursos: document.getElementById("courses-grid"),
  vacio: document.getElementById("empty-state"),
  error: document.getElementById("error-state"),
  avisoPruebas: document.getElementById("demo-notice"),
  ultimaActualizacion: document.getElementById("last-update"),
  limpiarFiltros: document.getElementById("reset-filters"),
  reintentar: document.getElementById("retry-load")
};

let todosLosCursos = [];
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
  await cargarCatalogo();
}

/* =========================================
   EVENTOS
   ========================================= */

function conectarEventos() {
  ELEMENTOS.busqueda.addEventListener("input", filtrarCursos);

  ELEMENTOS.limpiarBusqueda.addEventListener("click", () => {
    ELEMENTOS.busqueda.value = "";
    filtrarCursos();
    ELEMENTOS.busqueda.focus();
  });

  [
    ELEMENTOS.tema,
    ELEMENTOS.idioma,
    ELEMENTOS.nivel,
    ELEMENTOS.gratuidad,
    ELEMENTOS.perfil,
    ELEMENTOS.proveedor,
    ELEMENTOS.orden
  ].forEach(control => {
    control.addEventListener("change", filtrarCursos);
  });

  ELEMENTOS.limpiarFiltros.addEventListener("click", limpiarFiltros);
  ELEMENTOS.reintentar.addEventListener("click", cargarCatalogo);
}

/* =========================================
   CARGA DE INFORMACIÓN
   ========================================= */

async function cargarCatalogo() {
  mostrarEstado("cargando");

  try {
    const [respuestaCursos, respuestaAjustes] = await Promise.all([
      fetch(CONFIG.archivoCursos + "?v=" + Date.now()),
      fetch(CONFIG.archivoAjustes + "?v=" + Date.now())
    ]);

    if (!respuestaCursos.ok) {
      throw new Error("No se pudo cargar el archivo de cursos.");
    }

    if (!respuestaAjustes.ok) {
      throw new Error("No se pudo cargar el archivo de ajustes.");
    }

    const datos = await respuestaCursos.json();
    const datosAjustes = await respuestaAjustes.json();

    if (!Array.isArray(datos.cursos)) {
      throw new Error("El catálogo no contiene una lista válida de cursos.");
    }

    ajustes = {
      ...ajustes,
      ...datosAjustes
    };

    todosLosCursos = datos.cursos.filter(curso => {
      if (!ajustes.publicar_cursos_de_prueba && curso.es_prueba) {
        return false;
      }

      return true;
    });

    actualizarFecha(datos.ultima_actualizacion);
    actualizarFiltros();
    actualizarAvisoPruebas();
    filtrarCursos();

  } catch (error) {
    console.error("Error al cargar Dial de Cursos:", error);
    mostrarEstado("error");
    ELEMENTOS.resultados.textContent = "No se pudo cargar el catálogo.";
  }
}

/* =========================================
   ACTUALIZACIÓN DE FECHA
   ========================================= */

function actualizarFecha(fecha) {
  if (!fecha) {
    ELEMENTOS.ultimaActualizacion.textContent = "En preparación";
    return;
  }

  const fechaValida = new Date(fecha);

  if (Number.isNaN(fechaValida.getTime())) {
    ELEMENTOS.ultimaActualizacion.textContent = "No disponible";
    return;
  }

  ELEMENTOS.ultimaActualizacion.textContent =
    fechaValida.toLocaleDateString("es-PE", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      timeZone: "UTC"
    });
}

/* =========================================
   FILTROS DINÁMICOS
   ========================================= */

function actualizarFiltros() {
  llenarOpciones(
    ELEMENTOS.idioma,
    todosLosCursos.map(curso => curso.idioma)
  );

  llenarOpciones(
    ELEMENTOS.proveedor,
    todosLosCursos.map(curso => curso.proveedor)
  );
}

function llenarOpciones(elemento, valores) {
  const seleccionActual = elemento.value;

  const valoresUnicos = [...new Set(
    valores.filter(valor => typeof valor === "string" && valor.trim())
  )].sort((a, b) => a.localeCompare(b, "es"));

  while (elemento.options.length > 1) {
    elemento.remove(1);
  }

  valoresUnicos.forEach(valor => {
    const opcion = document.createElement("option");
    opcion.value = valor;
    opcion.textContent = valor;
    elemento.appendChild(opcion);
  });

  if (valoresUnicos.includes(seleccionActual)) {
    elemento.value = seleccionActual;
  }
}

/* =========================================
   AVISO DE DEMOSTRACIÓN
   ========================================= */

function actualizarAvisoPruebas() {
  const hayPruebas = todosLosCursos.some(curso => curso.es_prueba);

  ELEMENTOS.avisoPruebas.hidden = !hayPruebas;
}

/* =========================================
   FILTRADO
   ========================================= */

function filtrarCursos() {
  const texto = normalizar(ELEMENTOS.busqueda.value);
  const tema = ELEMENTOS.tema.value;
  const idioma = ELEMENTOS.idioma.value;
  const nivel = ELEMENTOS.nivel.value;
  const gratuidad = ELEMENTOS.gratuidad.value;
  const perfil = ELEMENTOS.perfil.value;
  const proveedor = ELEMENTOS.proveedor.value;

  let resultados = todosLosCursos.filter(curso => {

    const textoCompleto = normalizar([
      curso.titulo,
      curso.proveedor,
      curso.descripcion,
      curso.tema,
      curso.idioma,
      curso.nivel,
      curso.perfil_sugerido
    ].filter(Boolean).join(" "));

    const coincideTexto = !texto || textoCompleto.includes(texto);

    const coincideTema = !tema || curso.tema === tema;
    const coincideIdioma = !idioma || curso.idioma === idioma;
    const coincideNivel = !nivel || curso.nivel === nivel;
    const coincideGratuidad = !gratuidad || curso.gratuidad === gratuidad;
    const coincidePerfil = !perfil || curso.perfil_sugerido === perfil;
    const coincideProveedor = !proveedor || curso.proveedor === proveedor;

    return (
      coincideTexto &&
      coincideTema &&
      coincideIdioma &&
      coincideNivel &&
      coincideGratuidad &&
      coincidePerfil &&
      coincideProveedor
    );
  });

  ordenarCursos(resultados);

  mostrarCursos(resultados);
}

/* =========================================
   NORMALIZACIÓN DE TEXTO
   ========================================= */

function normalizar(texto) {
  return String(texto || "")
    .toLocaleLowerCase("es")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim();
}

/* =========================================
   ORDENAMIENTO
   ========================================= */

function ordenarCursos(cursos) {
  if (ELEMENTOS.orden.value === "alphabetical") {
    cursos.sort((a, b) =>
      String(a.titulo).localeCompare(String(b.titulo), "es")
    );
    return;
  }

  cursos.sort((a, b) => {
    return (
      fechaNumero(b.fecha_incorporacion) -
      fechaNumero(a.fecha_incorporacion)
    );
  });
}

function fechaNumero(fecha) {
  if (!fecha) return 0;

  const valor = new Date(fecha + "T00:00:00Z").getTime();

  return Number.isNaN(valor) ? 0 : valor;
}

/* =========================================
   MOSTRAR CURSOS
   ========================================= */

function mostrarCursos(cursos) {
  ELEMENTOS.cursos.replaceChildren();

  mostrarEstado("resultados");

  ELEMENTOS.resultados.textContent =
    cursos.length === 1
      ? "1 curso encontrado"
      : cursos.length + " cursos encontrados";

  if (cursos.length === 0) {
    mostrarEstado("vacio");
    return;
  }

  cursos.forEach(curso => {
    ELEMENTOS.cursos.appendChild(crearFicha(curso));
  });
}

/* =========================================
   CREACIÓN DE FICHAS
   ========================================= */

function crearFicha(curso) {
  const tarjeta = document.createElement("article");
  tarjeta.className = "course-card";

  const cabecera = document.createElement("div");
  cabecera.className = "card-top";

  const tema = crearElemento("span", "topic-tag", curso.tema || "Sin tema");
  cabecera.appendChild(tema);

  if (curso.es_prueba) {
    cabecera.appendChild(
      crearElemento("span", "demo-tag", "PRUEBA")
    );
  } else if (esNuevo(curso.fecha_incorporacion)) {
    cabecera.appendChild(
      crearElemento("span", "new-tag", "NUEVO")
    );
  }

  const titulo = crearElemento("h3", "", curso.titulo);

  const proveedor = crearElemento(
    "p",
    "course-provider",
    curso.proveedor || "Proveedor no especificado"
  );

  const descripcion = crearElemento(
    "p",
    "course-description",
    curso.descripcion || "Sin descripción disponible."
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
    crearElemento("strong", "", curso.gratuidad || "Gratuidad pendiente")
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

  if (curso.es_prueba) {
    tarjeta.appendChild(
      crearElemento(
        "span",
        "course-link",
        "Enlace ficticio: curso de demostración"
      )
    );
  } else {
    const enlace = document.createElement("a");
    enlace.className = "course-link";
    enlace.textContent = "Consultar curso →";
    enlace.href = curso.url;
    enlace.target = "_blank";
    enlace.rel = "noopener noreferrer";

    tarjeta.appendChild(enlace);
  }

  return tarjeta;
}

/* =========================================
   ELEMENTOS HTML SEGUROS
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
   CURSOS NUEVOS
   ========================================= */

function esNuevo(fecha) {
  if (!fecha) return false;

  const fechaCurso = new Date(fecha + "T00:00:00Z");

  if (Number.isNaN(fechaCurso.getTime())) return false;

  const ahora = new Date();
  const limite = new Date(ahora);

  limite.setUTCDate(
    limite.getUTCDate() - (ajustes.dias_nuevo || CONFIG.diasNuevo)
  );

  return fechaCurso >= limite && fechaCurso <= ahora;
}

/* =========================================
   LIMPIAR FILTROS
   ========================================= */

function limpiarFiltros() {
  ELEMENTOS.busqueda.value = "";
  ELEMENTOS.tema.value = "";
  ELEMENTOS.idioma.value = "";
  ELEMENTOS.nivel.value = "";
  ELEMENTOS.gratuidad.value = "";
  ELEMENTOS.perfil.value = "";
  ELEMENTOS.proveedor.value = "";
  ELEMENTOS.orden.value = "recent";

  filtrarCursos();
}

/* =========================================
   ESTADOS DE LA INTERFAZ
   ========================================= */

function mostrarEstado(estado) {
  ELEMENTOS.cursos.hidden = estado !== "resultados";
  ELEMENTOS.vacio.hidden = estado !== "vacio";
  ELEMENTOS.error.hidden = estado !== "error";

  if (estado === "cargando") {
    ELEMENTOS.cursos.hidden = false;
    ELEMENTOS.cursos.replaceChildren(
      crearElemento("div", "loading-message", "Cargando catálogo...")
    );
    ELEMENTOS.vacio.hidden = true;
    ELEMENTOS.error.hidden = true;
  }
}
