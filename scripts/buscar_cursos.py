import json
import time
import hashlib
import re

from pathlib import Path
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import (
    urlencode, urlsplit, urlunsplit, unquote, parse_qsl
)
from urllib.error import HTTPError, URLError

RAIZ = Path(__file__).resolve().parents[1]
FUENTES = RAIZ / "data" / "fuentes.json"
HALLAZGOS = RAIZ / "logs" / "hallazgos.json"

INDICE = "https://index.commoncrawl.org/collinfo.json"

FUENTES_POR_DIA = 3
MAXIMO_POR_FUENTE = 25

PATRONES = {
    "GEN-001": [
        "www.coursera.org/learn/*",
        "www.coursera.org/es/learn/*"
    ],
    "GEN-002": [
        "www.edx.org/learn/*",
        "www.edx.org/course/*"
    ],
    "GEN-003": ["www.futurelearn.com/courses/*"],
    "GEN-004": ["www.open.edu/openlearn/*"],
    "GEN-005": ["www.santanderopenacademy.com/es/courses/*"],
    "GEN-006": ["www.udemy.com/course/*"],
    "MKT-001": ["academy.hubspot.com/es/courses/*"],
    "MKT-002": ["skillshop.withgoogle.com/*"],
    "MKT-003": ["www.facebook.com/business/learn/*"],
    "MKT-004": ["www.semrush.com/academy/courses/*"],
    "IA-001": ["course.elementsofai.com/*"],
    "IA-002": [
        "learn.microsoft.com/es-es/training/modules/*",
        "learn.microsoft.com/es-es/training/paths/*"
    ],
    "IA-003": ["skillsbuild.org/*"],
    "IA-004": ["skillbuilder.aws/learn/*"],
    "IA-005": ["www.kaggle.com/learn/*"],
    "IA-006": ["academy.openai.com/pages/*"],
    "SOS-001": ["www.learningfornature.org/es/courses/*"],
    "SOS-002": ["aulavirtual.iadb.org/course/*"],
    "SOS-003": ["unccelearn.org/course/*"],
    "SOS-004": ["elearning.fao.org/course/*"],
    "SOS-005": ["elearning.unep.org/course/*"],
    "REF-001": ["www.classcentral.com/course/*"]
}

PALABRAS_CLAVE = {
    "Marketing digital": [
        "marketing", "branding", "publicidad",
        "advertising", "seo", "ecommerce",
        "comunicacion", "consumer", "social-media",
        "digital-marketing", "analytics",
        "customer", "ventas", "sales"
    ],
    "Inteligencia Artificial": [
        "inteligencia-artificial",
        "artificial-intelligence",
        "machine-learning", "deep-learning",
        "generative-ai", "genai", "chatgpt",
        "prompt", "automation", "automatizacion",
        "python", "copilot", "ai", "ia"
    ],
    "Sostenibilidad": [
        "sostenibilidad", "sustentabilidad",
        "sustainability", "sustainable",
        "climate", "climatico", "esg",
        "circular", "environment", "ambiental",
        "biodiversidad", "biodiversity",
        "water", "agua", "energia", "carbon",
        "desarrollo-sostenible"
    ]
}


def leer_json(ruta, defecto):
    if ruta.exists():
        return json.loads(
            ruta.read_text(encoding="utf-8")
        )

    return defecto


def guardar_json(ruta, datos):
    ruta.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporal = ruta.with_suffix(".tmp")

    temporal.write_text(
        json.dumps(
            datos,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    temporal.replace(ruta)


def obtener(url):
    solicitud = Request(
        url,
        headers={
            "User-Agent": "DialDeCursos/1.0"
        }
    )

    with urlopen(
        solicitud,
        timeout=45
    ) as respuesta:

        contenido = respuesta.read(8000001)

        if len(contenido) > 8000000:
            raise ValueError(
                "Respuesta demasiado grande"
            )

        return contenido.decode("utf-8")


def normalizar_url(url):
    partes = urlsplit(url)

    if partes.scheme not in ("http", "https"):
        return ""

    if not partes.hostname:
        return ""

    parametros = [
        (clave, valor)
        for clave, valor in parse_qsl(
            partes.query,
            keep_blank_values=True
        )
        if not clave.lower().startswith("utm_")
        and clave not in ("fbclid", "gclid")
    ]

    return urlunsplit((
        partes.scheme,
        partes.netloc.lower(),
        partes.path.rstrip("/"),
        urlencode(sorted(parametros)),
        ""
    ))


def extraer_urls(datos):
    urls = set()

    if isinstance(datos, dict):

        for valor in datos.values():
            urls.update(
                extraer_urls(valor)
            )

    elif isinstance(datos, list):

        for valor in datos:
            urls.update(
                extraer_urls(valor)
            )

    elif isinstance(datos, str):

        if datos.startswith(
            ("https://", "http://")
        ):

            url = normalizar_url(datos)

            if url:
                urls.add(url)

    return urls


def clasificar(url, categorias):
    texto = unquote(
        urlsplit(url).path
    ).lower()

    coincidencias = []

    for categoria in categorias:

        palabras = PALABRAS_CLAVE.get(
            categoria, []
        )

        puntuacion = sum(
            bool(
                re.search(
                    r"(?<![a-z0-9])"
                    + re.escape(palabra)
                    + r"(?![a-z0-9])",
                    texto
                )
            )
            for palabra in palabras
        )

        if puntuacion > 0:
            coincidencias.append(
                (puntuacion, categoria)
            )

    if coincidencias:
        return max(coincidencias)[1]

    if len(categorias) == 1:
        return categorias[0]

    return None


def consultar_indice(api, patron, visita):

    parametros = {
        "url": patron,
        "output": "json",
        "pageSize": 1,
        "showNumPages": "true"
    }

    try:

        informacion = json.loads(
            obtener(
                api + "?" + urlencode(parametros)
            )
        )

    except HTTPError as error:

        if error.code == 404:
            return []

        raise

    paginas = int(
        informacion.get("pages", 0)
    )

    if paginas == 0:
        return []

    time.sleep(6)

    consulta = [
        ("url", patron),
        ("output", "json"),
        ("pageSize", "1"),
        ("page", str(visita % paginas)),
        ("filter", "status:200"),
        ("filter", "mime:text/html"),
        ("limit", "1200")
    ]

    try:

        contenido = obtener(
            api + "?" + urlencode(consulta)
        )

    except HTTPError as error:

        if error.code == 404:
            return []

        raise

    return [
        json.loads(linea)
        for linea in contenido.splitlines()
        if linea.strip()
    ]


def ejecutar():

    hoy = datetime.now(
        timezone.utc
    ).date().isoformat()

    configuracion = leer_json(
        FUENTES,
        {}
    )

    fuentes = [
        fuente
        for fuente in configuracion.get(
            "fuentes", []
        )
        if fuente.get("habilitada", False)
    ]

    if not fuentes:
        raise SystemExit(
            "No hay fuentes habilitadas."
        )

    registro = leer_json(
        HALLAZGOS,
        {
            "version": 2,
            "ultima_actualizacion": None,
            "cursor": 0,
            "visitas": {},
            "candidatos": []
        }
    )

    errores_anteriores = registro.get(
        "errores_ultima_ejecucion",
        []
    )

    if (
        registro.get("ultima_ejecucion") == hoy
        and not errores_anteriores
    ):
        print(
            "Ya se realizó la búsqueda de hoy."
        )
        return

    if registro.get("ultima_ejecucion") == hoy:

        limite_detectado = any(
            error.get("codigo") in (429, 503)
            for error in errores_anteriores
        )

        if limite_detectado:
            print(
                "Servicio limitado temporalmente. "
                "Se esperará hasta el siguiente día."
            )
            return

    colecciones = json.loads(
        obtener(INDICE)
    )

    coleccion = colecciones[0]
    api = coleccion["cdx-api"]

    existentes = extraer_urls(registro)

    for nombre in (
        "cursos.json",
        "pendientes.json"
    ):

        existentes.update(
            extraer_urls(
                leer_json(
                    RAIZ / "data" / nombre,
                    {}
                )
            )
        )

    cursor = registro.get(
        "cursor", 0
    ) % len(fuentes)

    visitas = registro.setdefault(
        "visitas", {}
    )

    nuevos = 0
    errores = []

    for i in range(
        min(FUENTES_POR_DIA, len(fuentes))
    ):

        fuente = fuentes[
            (cursor + i) % len(fuentes)
        ]

        identificador = fuente["id"]

        patrones = PATRONES.get(
            identificador,
            [fuente["dominio"] + "/*"]
        )

        visita = visitas.get(
            identificador, 0
        )

        patron = patrones[
            visita % len(patrones)
        ]

        print(
            "Consultando:",
            fuente["nombre"]
        )

        time.sleep(6)

        try:

            resultados = consultar_indice(
                api,
                patron,
                visita // len(patrones)
            )

        except (
            HTTPError,
            URLError,
            TimeoutError,
            ValueError
        ) as error:

            codigo = (
                error.code
                if isinstance(error, HTTPError)
                else None
            )

            errores.append({
                "fuente": fuente["nombre"],
                "codigo": codigo,
                "error": str(error)
            })

            print(
                "Error en:",
                fuente["nombre"],
                str(error)
            )

            registro["cursor"] = (
                cursor + i + 1
            ) % len(fuentes)

            visitas[identificador] = visita + 1

            if codigo in (429, 503):

                print(
                    "Límite temporal del servicio. "
                    "Se detiene la búsqueda."
                )

                break

            time.sleep(15)

            continue

        visitas[identificador] = visita + 1

        registro["cursor"] = (
            cursor + i + 1
        ) % len(fuentes)

        encontrados = 0

        for resultado in resultados:

            url = normalizar_url(
                resultado.get("url", "")
            )

            if not url or url in existentes:
                continue

            categoria = clasificar(
                url,
                fuente.get("categorias", [])
            )

            if not categoria:
                continue

            codigo = hashlib.sha256(
                url.encode("utf-8")
            ).hexdigest()[:12]

            candidato = {
                "id": "HAL-" + codigo,
                "titulo": None,
                "url": url,
                "fuente": fuente["nombre"],
                "categoria_propuesta": categoria,
                "fecha_deteccion": hoy,
                "metodo": "common_crawl",
                "fecha_archivo": resultado.get(
                    "timestamp"
                ),
                "estado": "pendiente_verificacion",
                "gratuidad_verificada": False,
                "certificado_verificado": False,
                "vigencia_verificada": False,
                "publicado": False
            }

            registro["candidatos"].append(
                candidato
            )

            existentes.add(url)

            nuevos += 1
            encontrados += 1

            if encontrados >= MAXIMO_POR_FUENTE:
                break

        print(
            "Candidatos encontrados:",
            encontrados
        )

    registro["ultima_ejecucion"] = hoy

    registro["ultima_actualizacion"] = (
        datetime.now(timezone.utc).isoformat()
    )

    registro["ultima_coleccion"] = (
        coleccion["id"]
    )

    registro["errores_ultima_ejecucion"] = (
        errores
    )

    guardar_json(
        HALLAZGOS,
        registro
    )

    print(
        "Nuevos candidatos:",
        nuevos
    )

    print(
        "Total acumulado:",
        len(registro["candidatos"])
    )

    print(
        "Errores:",
        len(errores)
    )


if __name__ == "__main__":
    ejecutar()
