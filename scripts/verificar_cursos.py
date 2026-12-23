import argparse
import hashlib
import json
import re
import time
import unicodedata

from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit, urljoin
from urllib.request import (
    Request,
    build_opener,
    HTTPRedirectHandler
)
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo

from depurar_hallazgos import normalizar, clave_url


RAIZ = Path(__file__).resolve().parents[1]

CATALOGO = RAIZ / "data/cursos.json"
FUENTES = RAIZ / "data/fuentes.json"
HALLAZGOS = RAIZ / "logs/hallazgos_depurados.json"
REPORTE = RAIZ / "logs/verificacion_automatica.json"

AGENTE = (
    "DialDeCursos/1.0 "
    "(verificacion de cursos; marketingensintonia.com)"
)

TEMAS = {
    "Marketing digital": "MKT",
    "Inteligencia Artificial": "IA",
    "Sostenibilidad": "SOS"
}


def hoy():
    return datetime.now(
        ZoneInfo("America/Lima")
    ).date().isoformat()


def leer(p, defecto=None):

    if not p.exists() and defecto is not None:
        return defecto

    return json.loads(
        p.read_text(encoding="utf-8")
    )


def guardar(p, datos):

    p.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    tmp = p.with_suffix(".tmp")

    tmp.write_text(
        json.dumps(
            datos,
            ensure_ascii=False,
            indent=2
        ) + "\n",
        encoding="utf-8"
    )

    tmp.replace(p)


def limpiar(s):

    return " ".join(s.split()) if isinstance(s, str) else ""


def texto(s):

    return "".join(
        c for c in unicodedata.normalize(
            "NFD",
            limpiar(s).lower()
        )
        if unicodedata.category(c) != "Mn"
    )


def hay(s, patron):

    return bool(re.search(patron, s, re.I))


def dominio_valido(url, dominio):

    try:

        u = urlsplit(url)

        h = (u.hostname or "").lower()

        d = dominio.lower().strip(".")

        return (
            u.scheme == "https"
            and not u.username
            and not u.password
            and u.port in (None, 443)
            and (
                h == d
                or h.endswith("." + d)
            )
        )

    except ValueError:

        return False


def fuente_de(url, fuentes):

    posibles = [
        f for f in fuentes

        if f.get("habilitada")

        and f.get("tipo") != "buscador_secundario"

        and dominio_valido(url, f["dominio"])
    ]

    return max(
        posibles,
        key=lambda f: len(f["dominio"]),
        default=None
    )


class SinRedireccion(HTTPRedirectHandler):

    def redirect_request(
        self,
        req,
        fp,
        code,
        msg,
        headers,
        newurl
    ):

        return None


OPENER = build_opener(SinRedireccion())

ROBOTS = {}

ULTIMO = {}

PAUSADOS = {}


def peticion(url, max_bytes):

    host = urlsplit(url).hostname

    espera = max(
        0,
        1.0 - (
            time.monotonic()
            - ULTIMO.get(host, 0)
        )
    )

    if espera:
        time.sleep(espera)

    ULTIMO[host] = time.monotonic()

    req = Request(
        url,
        headers={
            "User-Agent": AGENTE,
            "Accept": "text/html,application/xhtml+xml,text/plain"
        }
    )

    with OPENER.open(req, timeout=8) as r:

        cuerpo = r.read(max_bytes + 1)

        if len(cuerpo) > max_bytes:
            raise ValueError("Respuesta demasiado extensa")

        return cuerpo.decode(
            r.headers.get_content_charset() or "utf-8",
            errors="replace"
        )


def permiso_robots(url):

    u = urlsplit(url)

    origen = f"https://{u.netloc}"

    if origen not in ROBOTS:

        rp = RobotFileParser(
            origen + "/robots.txt"
        )

        try:

            rp.parse(
                peticion(
                    origen + "/robots.txt",
                    512_000
                ).splitlines()
            )

        except HTTPError as e:

            if e.code == 404:

                rp.allow_all = True

            else:

                ROBOTS[origen] = None

                return False

        except (OSError, ValueError):

            ROBOTS[origen] = None

            return False

        ROBOTS[origen] = rp

    rp = ROBOTS[origen]

    return (
        rp is not None

        and rp.can_fetch("DialDeCursos", url)
    )


def descargar(url, fuente):

    for _ in range(4):

        if not dominio_valido(
            url,
            fuente["dominio"]
        ):

            return (
                None,
                url,
                "Redireccion fuera de la fuente permitida"
            )

        host = urlsplit(url).hostname

        if host in PAUSADOS:

            return None, url, PAUSADOS[host]

        if not permiso_robots(url):

            return (
                None,
                url,
                "robots.txt impide o no permite confirmar el acceso"
            )

        try:

            return peticion(url, 3_000_000), url, None

        except HTTPError as e:

            if (
                e.code in (301, 302, 303, 307, 308)
                and e.headers.get("Location")
            ):

                url = urljoin(
                    url,
                    e.headers["Location"]
                )

                continue

            if e.code in (401, 403, 429, 503):

                PAUSADOS[host] = (
                    f"HTTP {e.code}; "
                    "fuente pausada en esta ejecucion"
                )

            return None, url, f"HTTP {e.code}"

        except (OSError, ValueError) as e:

            return None, url, type(e).__name__

    return None, url, "Demasiadas redirecciones"


class Ficha(HTMLParser):

    def __init__(self):

        super().__init__(
            convert_charrefs=True
        )

        self.jsonld = []
        self.meta = {}
        self.partes = []
        self.titulos = []
        self.ld = None
        self.ocultos = []
        self.en_h1 = False

    def handle_starttag(self, tag, attrs):

        a = dict(attrs)

        if (
            tag == "script"
            and (a.get("type") or "").lower()
            == "application/ld+json"
        ):

            self.ld = []

        if tag in {
            "script",
            "style",
            "nav",
            "footer",
            "aside",
            "noscript",
            "header"
        }:

            self.ocultos.append(tag)

        if tag == "meta":

            k = a.get("property") or a.get("name")

            if k and a.get("content"):

                self.meta[k.lower()] = a["content"]

        if tag == "h1":

            self.en_h1 = True

    def handle_endtag(self, tag):

        if tag == "script" and self.ld is not None:

            try:

                self.jsonld.append(
                    json.loads("".join(self.ld))
                )

            except (ValueError, TypeError):

                pass

            self.ld = None

        if (
            self.ocultos
            and tag == self.ocultos[-1]
        ):

            self.ocultos.pop()

        if tag == "h1":

            self.en_h1 = False

    def handle_data(self, data):

        if self.ld is not None:

            self.ld.append(data)

        if not self.ocultos:

            s = limpiar(data)

            if s:

                self.partes.append(s)

                if self.en_h1:

                    self.titulos.append(s)


def objetos(value):

    if isinstance(value, dict):

        yield value

        for x in value.values():

            if isinstance(x, (dict, list)):

                yield from objetos(x)

    elif isinstance(value, list):

        for x in value:

            yield from objetos(x)


def es_curso(d):

    t = d.get("@type", [])

    if isinstance(t, str):

        t = [t]

    return isinstance(t, list) and any(

        isinstance(x, str)

        and x.rstrip("/").split("/")[-1] == "Course"

        for x in t

    )


def nombre(v):

    if isinstance(v, dict):

        return limpiar(v.get("name"))

    if isinstance(v, list):

        return " / ".join(
            x for x in (nombre(i) for i in v)
            if x
        )

    return limpiar(v)


def idioma(v):

    if isinstance(v, list):

        return " e ".join(
            dict.fromkeys(
                x for x in (idioma(i) for i in v)
                if x
            )
        )

    if isinstance(v, dict):

        v = v.get("name") or v.get("alternateName")

    n = texto(v)

    if n in (
        "es", "es-es", "es-419",
        "spanish", "espanol", "castellano"
    ):

        return "Español"

    if n in (
        "en", "en-us", "en-gb",
        "english", "ingles"
    ):

        return "Inglés"

    if n in (
        "pt", "pt-br",
        "portuguese", "portugues"
    ):

        return "Portugués"

    if n in (
        "fr", "fr-fr",
        "french", "frances"
    ):

        return "Francés"

    return ""


PATRONES_TEMA = {

    "Marketing digital": (
        r"\b(marketing|publicidad|advertising|seo|sem|"
        r"branding|mercadotecnia|social media|redes sociales|"
        r"content strategy|comercio electronico|e-commerce|"
        r"ecommerce|digital sales|ventas digitales)\b"
    ),

    "Inteligencia Artificial": (
        r"\b(inteligencia artificial|artificial intelligence|"
        r"machine learning|deep learning|generative ai|"
        r"ia generativa|neural networks|redes neuronales|"
        r"llm|modelos de lenguaje|chatgpt|prompt engineering|"
        r"aprendizaje automatico|computer vision|"
        r"procesamiento de lenguaje natural)\b"
    ),

    "Sostenibilidad": (
        r"\b(sostenibilidad|sustentabilidad|sustainable|"
        r"sustainability|climate change|cambio climatico|"
        r"circular economy|economia circular|"
        r"biodiversidad|biodiversity|renewable energy|"
        r"energia renovable|saneamiento|sanitation|"
        r"water management|gestion del agua|"
        r"decarbonization|descarbonizacion|"
        r"environmental|ambiental|esg|sdgs|ods)\b"
    )

}


ARCHIVADO = (
    r"\b(this course is archived|"
    r"this course has been archived|"
    r"this course is no longer available|"
    r"course is no longer available|"
    r"este curso esta archivado|"
    r"este curso ha sido archivado|"
    r"este curso ya no esta disponible)\b"
)

CERRADO = (
    r"\b(enrollment is closed|"
    r"enrolment is closed|"
    r"registration is closed|"
    r"inscripciones cerradas|"
    r"matricula cerrada|"
    r"curso finalizado|"
    r"this course has ended)\b"
)

ACTIVO = (
    r"\b(enroll now|enrol now|"
    r"enroll for free|enrol for free|"
    r"start learning now|start course now|"
    r"register now|inscribete ahora|"
    r"inscribirse ahora|inscribete gratis|"
    r"matriculate ahora|comienza ahora|"
    r"empezar ahora)\b"
)

GRATIS = (
    r"\b(free course|free online course|"
    r"this course is free|course is free of charge|"
    r"course content is free|"
    r"access all course content for free|"
    r"curso gratuito|curso en linea gratuito|"
    r"este curso es gratuito|"
    r"contenido del curso es gratuito|"
    r"acceso gratuito a todo el contenido)\b"
)

AUDITAR = (
    r"\b(audit for free|free audit|"
    r"audit this course for free|"
    r"auditar gratis|auditoria gratuita|"
    r"acceso gratuito en modalidad de auditoria)\b"
)

CERTIFICADO = (
    r"\b(free certificate|"
    r"certificate included for free|"
    r"free course and certificate|"
    r"certificado gratuito|"
    r"certificado incluido sin costo|"
    r"curso gratuito con certificado)\b"
)

SIN_CERTIFICADO = (
    r"\b(no free certificate|"
    r"not include a free certificate|"
    r"no incluye certificado gratuito|"
    r"no certificate|certificate not included|"
    r"certificate is not included|"
    r"paid certificate|certificate for a fee|"
    r"sin certificado|certificado no incluido|"
    r"certificado de pago)\b"
)

PRUEBA = (
    r"\b(free trial|prueba gratuita|"
    r"free preview|preview only|"
    r"vista previa gratuita|first module free|"
    r"primer modulo gratis|first lesson free)\b"
)


def evaluar(html, item, fuente, url):

    p = Ficha()

    p.feed(html)

    h1 = limpiar(" ".join(p.titulos))

    principal = texto(
        h1 + " " + " ".join(p.partes[:220])
    )

    candidatos = [

        d for d in objetos(p.jsonld)

        if es_curso(d)

        and nombre(d.get("name"))
    ]

    por_nombre = {
        nombre(d.get("name")): d
        for d in candidatos
    }

    curso = None

    if h1:

        exactos = [

            d for n, d in por_nombre.items()

            if texto(n) == texto(h1)
        ]

        if len(exactos) == 1:

            curso = exactos[0]

    if curso is None and len(por_nombre) == 1:

        candidato = next(
            iter(por_nombre.values())
        )

        if (
            h1
            and texto(
                nombre(candidato.get("name"))
            ) in texto(h1)
        ):

            curso = candidato

    titulo = (
        nombre(curso.get("name"))

        if curso

        else h1 or limpiar(p.meta.get("og:title"))
    )

    desc = (
        limpiar(curso.get("description"))

        if curso

        else ""
    )

    if not desc:

        desc = limpiar(
            p.meta.get("description")
            or p.meta.get("og:description")
        )

    datos = {

        "titulo": titulo,

        "descripcion": desc,

        "proveedor": fuente["nombre"],

        "url": url
    }

    if curso:

        prov = nombre(
            curso.get("provider")
        )

        if prov and texto(prov) != texto(fuente["nombre"]):

            datos["proveedor"] = (
                prov + " - " + fuente["nombre"]
            )

        datos["idioma"] = idioma(
            curso.get("inLanguage")
        )

        datos["duracion"] = (
            limpiar(curso.get("timeRequired"))
            or None
        )

        datos["nivel"] = (
            nombre(curso.get("educationalLevel"))
            or None
        )

    else:

        datos.update(
            idioma="",
            duracion=None,
            nivel=None
        )

    categorias = [

        t for t, patron in PATRONES_TEMA.items()

        if hay(
            texto(titulo + " " + desc),
            patron
        )

        and t in fuente.get("categorias", [])
    ]

    tema = (
        categorias[0]

        if len(categorias) == 1

        else ""
    )

    datos["tema"] = tema

    if hay(principal, ARCHIVADO):

        return (
            "archivado",
            datos,
            ["La ficha declara el curso archivado o no disponible"]
        )

    if hay(principal, CERRADO):

        return (
            "cerrado",
            datos,
            ["La ficha declara cierre de inscripcion"]
        )

    motivos = []

    if not curso:

        motivos.append(
            "No se identifico una ficha individual Course "
            "en los datos estructurados"
        )

    if (
        not titulo
        or not desc
        or not datos["idioma"]
        or not tema
    ):

        motivos.append(
            "Faltan titulo, descripcion, idioma "
            "o categoria inequívoca"
        )

    if not hay(principal, ACTIVO):

        motivos.append(
            "No se encontro evidencia de acceso "
            "o inscripcion actual"
        )

    if hay(principal, PRUEBA):

        motivos.append(
            "La pagina menciona una prueba o vista previa"
        )

    libre = (

        bool(
            curso
            and curso.get("isAccessibleForFree") is True
        )

        or hay(principal, GRATIS)

        or hay(principal, AUDITAR)
    )

    if (
        curso
        and curso.get("isAccessibleForFree") is False
        and not hay(principal, AUDITAR)
    ):

        motivos.append(
            "Los datos estructurados contradicen el acceso gratuito"
        )

    if not libre:

        motivos.append(
            "No hay evidencia expresa de acceso gratuito al curso"
        )

    cert = hay(principal, CERTIFICADO)

    sin = hay(principal, SIN_CERTIFICADO)

    auditar = hay(principal, AUDITAR)

    if cert and not sin:

        datos["gratuidad"] = "Gratis con certificado"

        datos["certificado_incluido"] = True

    elif not cert and (sin or auditar):

        datos["gratuidad"] = (

            "Gratis para auditar"

            if auditar

            else "Gratis sin certificado"
        )

        datos["certificado_incluido"] = False

    else:

        motivos.append(
            "Condicion del certificado no confirmada "
            "o contradictoria"
        )

    if motivos:

        return "revision", datos, motivos

    datos["descripcion"] = limpiar(

        re.sub(r"<[^>]+>", " ", desc)

    )[:500]

    if not datos["descripcion"]:

        return (
            "revision",
            datos,
            ["Descripcion no utilizable"]
        )

    return (

        "aprobado",

        datos,

        [
            "Ficha Course, tema, idioma, acceso gratuito, "
            "inscripcion y certificado identificados"
        ]
    )


def verificar(item, fuentes):

    url = normalizar(item.get("url"))

    fuente = fuente_de(url, fuentes)

    base = {

        "id_hallazgo": (
            item.get("id_hallazgo")
            or item.get("id")
        ),

        "url": url,

        "fecha": hoy()
    }

    if not fuente:

        return {

            **base,

            "estado": "revision",

            "motivos": [
                "Dominio fuera de fuentes oficiales habilitadas"
            ]
        }

    html, final, error = descargar(url, fuente)

    if error:

        estado = (

            "no_encontrado"

            if error in ("HTTP 404", "HTTP 410")

            else "no_verificado"
        )

        return {

            **base,

            "estado": estado,

            "motivos": [error]
        }

    estado, datos, motivos = evaluar(
        html,
        item,
        fuente,
        final
    )

    return {

        **base,

        "estado": estado,

        "fuente": fuente["nombre"],

        "datos": datos,

        "motivos": motivos
    }


def incorporar(
    catalogo,
    resultados_nuevos,
    resultados_previos,
    retirados
):

    existentes = catalogo["cursos"]

    conservar = []

    altas = 0

    bajas = 0

    por_url = {

        r["url"]: r

        for r in resultados_nuevos

        if r.get("publicado")
    }

    for c in existentes:

        u = normalizar(c.get("url"))

        r = por_url.get(u)

        anterior = resultados_previos.get(u, {})

        if (

            r

            and r["estado"] in (
                "archivado",
                "cerrado",
                "no_encontrado"
            )

            and anterior.get("estado") == r["estado"]

            and anterior.get("fecha")

            and anterior["fecha"] < hoy()
        ):

            retirados.append({

                "curso": c,

                "fecha": hoy(),

                "motivo": r["motivos"]
            })

            bajas += 1

            continue

        conservar.append(c)

    urls = {

        clave_url(normalizar(c["url"]))

        for c in conservar

        if normalizar(c.get("url"))
    }

    ids = {c["id"] for c in conservar}

    hallazgos_ids = {

        c.get("id_hallazgo")

        for c in conservar

        if c.get("id_hallazgo")
    }

    for r in resultados_nuevos:

        if (

            r.get("publicado")

            or r["estado"] != "aprobado"

            or r["fecha"] != hoy()
        ):

            continue

        d = r["datos"]

        url = normalizar(d["url"])

        hid = r.get("id_hallazgo")

        if (

            not url

            or clave_url(url) in urls

            or (hid and hid in hallazgos_ids)
        ):

            continue

        sufijo = hashlib.sha256(

            url.encode()

        ).hexdigest()[:12].upper()

        cid = TEMAS[d["tema"]] + "-AUTO-" + sufijo

        if cid in ids:

            continue

        conservar.append({

            **d,

            "id": cid,

            "url": url,

            "subcategoria": None,

            "perfil_sugerido": "Profesional",

            "fecha_incorporacion": hoy(),

            "ultima_verificacion": hoy(),

            "origen": "Verificacion automatica de la ficha oficial",

            "senales": 1,

            "fuentes_de_senal": [r["fuente"]],

            "puntaje_calidad": "medio",

            "vence_el": None,

            "verificado_en_pagina": True,

            "es_prueba": False,

            "id_hallazgo": hid,

            "evidencia_verificacion": r["motivos"]
        })

        urls.add(clave_url(url))

        ids.add(cid)

        if hid:

            hallazgos_ids.add(hid)

        altas += 1

    if altas or bajas:

        catalogo["cursos"] = conservar

        catalogo["ultima_actualizacion"] = hoy()

    return altas, bajas


def ejecutar(limite, publicar=False):

    fuentes = leer(FUENTES)["fuentes"]

    candidatos = leer(HALLAZGOS)["candidatos"]

    catalogo = leer(CATALOGO)

    existentes = catalogo["cursos"]

    previo = leer(
        REPORTE,
        {"resultados": []}
    )

    resultados = {

        r["url"]: r

        for r in previo.get("resultados", [])

        if r.get("url")
    }

    resultados_previos = dict(resultados)

    conocidas = {

        clave_url(normalizar(c["url"]))

        for c in existentes

        if normalizar(c.get("url"))
    }

    ids_publicados = {

        c.get("id_hallazgo")

        for c in existentes

        if c.get("id_hallazgo")
    }

    pendientes = [

        c for c in candidatos

        if normalizar(c.get("url"))

        and clave_url(normalizar(c["url"])) not in conocidas

        and c.get("id") not in ids_publicados
    ]

    pendientes.sort(

        key=lambda c: resultados.get(

            normalizar(c["url"]),

            {}

        ).get("fecha", "")
    )

    seleccion = []

    for tema in TEMAS:

        grupos = {}

        for c in pendientes:

            if c.get("categoria_propuesta") == tema:

                clave = (

                    c.get("fuente")

                    or urlsplit(c["url"]).hostname
                )

                grupos.setdefault(clave, []).append(c)

        parte = []

        while (

            len(parte) < max(1, limite // 3)

            and any(grupos.values())
        ):

            for grupo in grupos.values():

                if grupo and len(parte) < max(1, limite // 3):

                    parte.append(grupo.pop(0))

        seleccion.extend(parte)

    seleccion = seleccion[:limite]

    for c in pendientes:

        if len(seleccion) >= limite:

            break

        if c not in seleccion:

            seleccion.append(c)

    revisados = []

    for publicado, grupo in (
        (True, existentes),
        (False, seleccion)
    ):

        for item in grupo:

            try:

                r = verificar(item, fuentes)

            except (
                ValueError,
                TypeError,
                RecursionError,
                UnicodeError,
                OSError
            ) as error:

                r = {

                    "url": normalizar(item.get("url")),

                    "fecha": hoy(),

                    "estado": "no_verificado",

                    "motivos": [
                        "Error al procesar ficha: "
                        + type(error).__name__
                    ]
                }

            r["publicado"] = publicado

            resultados[r["url"]] = r

            revisados.append(r)

            print(r["estado"], r["url"])

    resumen = {}

    for r in revisados:

        resumen[r["estado"]] = (

            resumen.get(r["estado"], 0) + 1
        )

    retirados = previo.get("retirados", [])

    altas, bajas = (

        incorporar(
            catalogo,
            revisados,
            resultados_previos,
            retirados
        )

        if publicar

        else (0, 0)
    )

    resumen.update(

        cursos_incorporados=altas,

        cursos_retirados=bajas,

        candidatos_aprobables=sum(

            r["estado"] == "aprobado"

            and not r["publicado"]

            for r in revisados
        ),

        publicados_con_alerta=sum(

            r["publicado"]

            and r["estado"] in (
                "archivado",
                "cerrado",
                "no_encontrado"
            )

            for r in revisados
        )
    )

    guardar(

        REPORTE,

        {

            "version": 1,

            "fecha": hoy(),

            "modo": (

                "publicacion"

                if publicar

                else "vista_previa"
            ),

            "resumen": resumen,

            "resultados": list(resultados.values()),

            "retirados": retirados
        }
    )

    if publicar and (altas or bajas):

        guardar(CATALOGO, catalogo)

    print(
        "\n## Verificacion automatica — "
        + (
            "publicacion"
            if publicar
            else "vista previa"
        )
    )

    print(
        f"Cursos publicados comprobados: {len(existentes)}"
    )

    print(
        f"Candidatos evaluados: "
        f"{len(seleccion)} de {len(pendientes)}"
    )

    for k, v in sorted(resumen.items()):

        print(f"- {k}: {v}")

    print(

        "El catalogo fue actualizado."

        if altas or bajas

        else "El catalogo no fue modificado."
    )


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limite",
        type=int,
        default=30
    )

    parser.add_argument(
        "--publicar",
        action="store_true"
    )

    args = parser.parse_args()

    ejecutar(

        max(1, min(args.limite, 60)),

        args.publicar
    )
