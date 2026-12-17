import gzip
import hashlib
import json
import re
import time
import unicodedata
import xml.etree.ElementTree as ET

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, unquote
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

from depurar_hallazgos import normalizar, clave_url

RAIZ = Path(__file__).resolve().parents[1]
FUENTES = RAIZ / "data/fuentes.json"
HALLAZGOS = RAIZ / "logs/hallazgos.json"

MOTOR = "catalogos_oficiales_v1"
MAXIMO_POR_FUENTE = 25
FUENTES_POR_DIA = 3
MAX_XML = 16_000_000
MAX_DOCUMENTOS = 3

CATALOGOS = [
    {
        "id": "MKT-001",
        "indice": "https://academy.hubspot.com/sitemap.xml",
        "host": "academy.hubspot.com",
        "ruta": r"^/es/courses/[^/]+/?$",
        "espera": 10,
        "tipo": "sitemap"
    },
    {
        "id": "MKT-004",
        "indice": "https://es.semrush.com/academy/sitemap.xml",
        "host": "es.semrush.com",
        "ruta": r"^/academy/courses/[^/]+/?$",
        "espera": 20,
        "tipo": "sitemap"
    },
    {
        "id": "GEN-004",
        "indice": "https://www.open.edu/openlearn/rss/try-content",
        "host": "www.open.edu",
        "ruta": r"^/openlearn/.+",
        "espera": 10,
        "tipo": "rss"
    },
    {
        "id": "GEN-001",
        "indice": "https://www.coursera.org/sitemap.xml",
        "host": "www.coursera.org",
        "ruta": r"^/(?:es/)?learn/[^/]+/?$",
        "espera": 10,
        "tipo": "sitemap"
    },
    {
        "id": "GEN-002",
        "indice": "https://www.edx.org/sitemap.xml",
        "host": "www.edx.org",
        "ruta": r"^/(?:es/)?(?:learn/[^/]+/[^/]+|course/[^/]+)/?$",
        "espera": 10,
        "tipo": "sitemap"
    },
    {
        "id": "GEN-003",
        "indice": "https://www.futurelearn.com/sitemap.xml",
        "host": "www.futurelearn.com",
        "ruta": r"^/courses/[^/]+/?$",
        "espera": 10,
        "tipo": "sitemap"
    }
]

CLAVES = {
    "Marketing digital": [
        "marketing", "redes sociales", "social media",
        "inbound", "seo", "sem", "publicidad",
        "advertising", "branding", "ecommerce",
        "email", "content", "contenidos",
        "lead generation", "customer", "ventas"
    ],
    "Inteligencia Artificial": [
        "inteligencia artificial", "artificial intelligence",
        "generative ai", "machine learning",
        "deep learning", "chatgpt", "prompt",
        "copilot", "ai", "ia", "natural language"
    ],
    "Sostenibilidad": [
        "sustainability", "sustainable", "sostenibilidad",
        "sustentabilidad", "climate", "climatico",
        "environment", "ambiental", "biodiversity",
        "biodiversidad", "circular", "carbon",
        "agua", "water", "esg", "renewable"
    ]
}

NO_CURSOS = {
    "marketing", "sales", "service", "seo",
    "content", "content-marketing", "all", "free",
    "certification", "certifications", "webinars"
}


def leer(ruta, defecto):
    if ruta.exists():
        return json.loads(
            ruta.read_text(encoding="utf-8")
        )
    return defecto


def guardar(ruta, datos):
    ruta.parent.mkdir(parents=True, exist_ok=True)

    temporal = ruta.with_suffix(".tmp")

    temporal.write_text(
        json.dumps(
            datos,
            ensure_ascii=False,
            indent=2
        ) + "\n",
        encoding="utf-8"
    )

    temporal.replace(ruta)


def url_permitida(url, host):
    partes = urlsplit(url)

    return (
        partes.scheme == "https"
        and partes.hostname == host
        and partes.username is None
        and partes.password is None
        and partes.port in (None, 443)
    )


class RedireccionSegura(HTTPRedirectHandler):

    def __init__(self, host):
        self.host = host

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):

        if not url_permitida(newurl, self.host):
            raise ValueError(
                "Redireccion fuera del dominio oficial"
            )

        return super().redirect_request(
            req, fp, code, msg, headers, newurl
        )


def descargar_xml(url, host):

    if not url_permitida(url, host):
        raise ValueError(
            "URL fuera del dominio oficial"
        )

    solicitud = Request(
        url,
        headers={
            "User-Agent": "DialDeCursos/2.0",
            "Accept": "application/xml,text/xml,application/rss+xml,*/*"
        }
    )

    opener = build_opener(
        RedireccionSegura(host)
    )

    with opener.open(
        solicitud,
        timeout=30
    ) as respuesta:

        datos = respuesta.read(MAX_XML + 1)

    if len(datos) > MAX_XML:
        raise ValueError(
            "Indice demasiado grande"
        )

    if datos.startswith(b"\x1f\x8b"):
        import io

        with gzip.GzipFile(
            fileobj=io.BytesIO(datos)
        ) as archivo:

            datos = archivo.read(MAX_XML + 1)

    if len(datos) > MAX_XML:
        raise ValueError(
            "XML descomprimido demasiado grande"
        )

    if (
        b"<!DOCTYPE" in datos.upper()
        or b"<!ENTITY" in datos.upper()
    ):
        raise ValueError(
            "XML con declaraciones no admitidas"
        )

    return ET.fromstring(datos)


def texto_simple(texto):

    texto = unicodedata.normalize(
        "NFD", texto.lower()
    )

    texto = "".join(
        x for x in texto
        if unicodedata.category(x) != "Mn"
    )

    return re.sub(
        r"[^a-z0-9]+", " ", texto
    ).strip()


def clasificar(url, titulo, categorias):

    texto = texto_simple(
        unquote(urlsplit(url).path)
        + " "
        + (titulo or "")
    )

    puntuaciones = []

    for categoria in categorias:

        puntos = sum(
            bool(re.search(
                r"\b" + re.escape(palabra) + r"\b",
                texto
            ))
            for palabra in CLAVES.get(categoria, [])
        )

        if puntos:
            puntuaciones.append(
                (puntos, categoria)
            )

    if puntuaciones:
        return max(puntuaciones)[1]

    return None


def procesar_xml(raiz, tipo):

    nombre = raiz.tag.split("}")[-1].lower()

    enlaces = []
    indices = []

    if tipo == "rss" and nombre == "rss":

        for item in raiz.findall(".//item"):

            enlace = item.findtext("link")
            titulo = item.findtext("title")

            if enlace:
                enlaces.append(
                    (enlace.strip(), titulo)
                )

        return indices, enlaces

    if tipo == "rss" and nombre == "feed":

        for item in raiz.findall("{*}entry"):

            titulo = item.findtext("{*}title")

            for link in item.findall("{*}link"):

                if link.get("rel", "alternate") == "alternate":

                    enlace = link.get("href")

                    if enlace:
                        enlaces.append(
                            (enlace.strip(), titulo)
                        )

                    break

        return indices, enlaces

    if nombre == "sitemapindex":

        for item in raiz.findall("{*}sitemap"):

            enlace = item.findtext("{*}loc")

            if enlace:
                indices.append(enlace.strip())

    elif nombre == "urlset":

        for item in raiz.findall("{*}url"):

            enlace = item.findtext("{*}loc")

            if enlace:
                enlaces.append(
                    (enlace.strip(), None)
                )

    else:
        raise ValueError(
            "Formato de indice no reconocido"
        )

    return indices, enlaces


def consultar_catalogo(fuente, visita):

    cola = [fuente["indice"]]
    vistos = set()
    enlaces = []

    while cola and len(vistos) < MAX_DOCUMENTOS:

        url = cola.pop(0)

        if url in vistos:
            continue

        if vistos:
            time.sleep(fuente["espera"])

        vistos.add(url)

        raiz = descargar_xml(
            url, fuente["host"]
        )

        indices, encontrados = procesar_xml(
            raiz, fuente["tipo"]
        )

        enlaces.extend(encontrados)

        indices = sorted({
            x for x in indices
            if url_permitida(x, fuente["host"])
            and x not in vistos
        })

        prioritarios = [
            x for x in indices
            if re.search(
                r"course|learn|academy|curso|spanish|[-_/]es[-_/.]",
                x.lower()
            )
        ]

        grupo = prioritarios or indices

        if grupo:

            offset = (visita * 2) % len(grupo)

            cola.extend(
                grupo[offset:] + grupo[:offset]
            )

    return enlaces


def claves_existentes(registro):

    existentes = set()

    documentos = [
        registro.get("candidatos", []),

        leer(
            RAIZ / "data/cursos.json", {}
        ).get("cursos", []),

        leer(
            RAIZ / "data/pendientes.json", {}
        ).get("candidatos", [])
    ]

    for items in documentos:

        for item in items:

            url = normalizar(
                item.get("url")
            )

            if url:
                existentes.add(
                    clave_url(url)
                )

    return existentes


def agregar(
    registro, fuente, resultados, existentes, hoy
):

    lista = []

    for original, titulo in resultados:

        if not url_permitida(
            original, fuente["host"]
        ):
            continue

        url = normalizar(original)

        if not url:
            continue

        ruta = urlsplit(url).path

        if not re.fullmatch(
            fuente["ruta"], ruta
        ):
            continue

        slug = ruta.rstrip("/").split("/")[-1].lower()

        if (
            fuente["id"] in ("MKT-001", "MKT-004")
            and slug in NO_CURSOS
            and slug != "content-marketing"
        ):
            continue

        tema = clasificar(
            url, titulo, fuente["categorias"]
        )

        if not tema:
            continue

        lista.append(
            (url, titulo, tema)
        )

    lista.sort(
        key=lambda item: (
            not (
                "/es/" in item[0]
                or "es.semrush.com" in item[0]
            ),
            item[0]
        )
    )

    nuevos = 0

    for url, titulo, tema in lista:

        clave = clave_url(url)

        if clave in existentes:
            continue

        codigo = hashlib.sha256(
            url.encode("utf-8")
        ).hexdigest()[:12]

        registro["candidatos"].append({
            "id": "HAL-" + codigo,
            "titulo": titulo,
            "url": url,
            "fuente": fuente["nombre"],
            "categoria_propuesta": tema,
            "fecha_deteccion": hoy,
            "metodo": "catalogo_oficial",
            "fecha_archivo": null if False else None,
            "estado": "pendiente_verificacion",
            "gratuidad_verificada": False,
            "certificado_verificado": False,
            "vigencia_verificada": False,
            "publicado": False
        })

        existentes.add(clave)
        nuevos += 1

        if nuevos >= MAXIMO_POR_FUENTE:
            break

    return nuevos


def ejecutar():

    hoy = datetime.now(
        timezone.utc
    ).date().isoformat()

    configuracion = leer(FUENTES, {})

    habilitadas = {
        f["id"]: f
        for f in configuracion.get("fuentes", [])
        if f.get("habilitada", False)
    }

    fuentes = [
        {**habilitadas[c["id"]], **c}
        for c in CATALOGOS
        if c["id"] in habilitadas
    ]

    if not fuentes:
        raise SystemExit(
            "No hay catalogos oficiales habilitados."
        )

    registro = leer(HALLAZGOS, {
        "version": 2,
        "candidatos": [],
        "visitas": {},
        "cursor": 0
    })

    if (
        registro.get("motor") == MOTOR
        and registro.get("ultima_ejecucion") == hoy
    ):
        print(
            "Los catalogos oficiales ya se consultaron hoy."
        )
        return

    cursor = registro.get(
        "cursor_catalogos", 0
    ) % len(fuentes)

    visitas = registro.setdefault(
        "visitas", {}
    )

    existentes = claves_existentes(registro)

    errores = []
    nuevos = 0

    for i in range(
        min(FUENTES_POR_DIA, len(fuentes))
    ):

        fuente = fuentes[
            (cursor + i) % len(fuentes)
        ]

        identificador = fuente["id"]

        visita = visitas.get(
            identificador, 0
        )

        print(
            "Consultando:", fuente["nombre"]
        )

        try:

            resultados = consultar_catalogo(
                fuente, visita
            )

            cantidad = agregar(
                registro,
                fuente,
                resultados,
                existentes,
                hoy
            )

            nuevos += cantidad

            print(
                "Candidatos nuevos:", cantidad
            )

        except (
            HTTPError,
            URLError,
            TimeoutError,
            ValueError,
            OSError,
            ET.ParseError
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

            print("Error:", str(error))

        visitas[identificador] = visita + 1

        registro["cursor_catalogos"] = (
            cursor + i + 1
        ) % len(fuentes)

    registro["motor"] = MOTOR

    registro["ultima_ejecucion"] = hoy

    registro["ultima_actualizacion"] = (
        datetime.now(timezone.utc).isoformat()
    )

    registro["ultima_coleccion"] = None

    registro["errores_ultima_ejecucion"] = errores

    guardar(HALLAZGOS, registro)

    print("Nuevos candidatos:", nuevos)

    print(
        "Total acumulado:",
        len(registro["candidatos"])
    )

    print("Errores:", len(errores))


if __name__ == "__main__":
    ejecutar()
