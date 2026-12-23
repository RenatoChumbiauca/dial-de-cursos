import argparse
import hashlib
import re
from datetime import date
from urllib.parse import urljoin, urlsplit

import verificar_cursos as v


CATALOGOS = {
    "GEN-005": "https://www.santanderopenacademy.com/es/sites/courses/skills/business_marketing_strategy.html",
    "MKT-001": "https://academy.hubspot.com/es/courses/marketing",
    "MKT-004": "https://es.semrush.com/academy/courses/",
    "IA-002": "https://learn.microsoft.com/es-es/training/browse/",
    "SOS-001": "https://www.learningfornature.org/es/catalogue/",
    "SOS-002": "https://knowledge.iadb.org/es/catalogo-de-cursos"
}


SEMILLAS = {
    "GEN-005": [
        "https://app.santanderopenacademy.com/es/course/google-practical-ai-for-marketing",
        "https://app.santanderopenacademy.com/es/course/ai-automation-bots-online-course",
        "https://app.santanderopenacademy.com/es/course/chatgpt-fundamentals-online-course",
        "https://app.santanderopenacademy.com/es/course/conversion-turn-leads-customers-hubspot-crm"
    ],
    "MKT-001": [
        "https://academy.hubspot.com/es/courses/ai-for-marketers"
    ],
    "IA-002": [
        "https://learn.microsoft.com/es-es/training/paths/ai-concepts/",
        "https://learn.microsoft.com/es-es/training/paths/ai-fluency/",
        "https://learn.microsoft.com/es-es/training/paths/microsoft-ai/",
        "https://learn.microsoft.com/es-es/training/paths/intro-generative-ai-for-trainers/"
    ],
    "SOS-001": [
        "https://www.learningfornature.org/en/courses/connectivity-101-ecological-connectivity-for-people-and-planet/"
    ],
    "SOS-002": [
        "https://knowledge.iadb.org/es/curso/infraestructura-sostenible-una-vision-integral-para-el-desarrollo"
    ]
}


RUTAS = {
    "GEN-005": r"/es/course/[^/]+",
    "MKT-001": r"/es/courses/[^/]+",
    "MKT-004": r"/academy/courses/[^/]+",
    "IA-002": r"/es-es/training/paths/[^/]+",
    "SOS-001": r"/(?:es|en)/courses/[^/]+",
    "SOS-002": r"/es/curso/[^/]+"
}


POLITICAS = {
    "IA-002": "https://learn.microsoft.com/es-es/training/support/faq",
    "SOS-001": "https://www.learningfornature.org/es/"
}


MESES = (
    "enero febrero marzo abril mayo junio julio "
    "agosto septiembre octubre noviembre diciembre"
).split()

POLITICA_CACHE = {}


class Ficha(v.Ficha):

    def __init__(self):
        super().__init__()
        self.enlaces = []
        self.h1 = []
        self.primer_h1 = False
        self.fin_h1 = False

    def handle_starttag(self, tag, attrs):

        if tag != "header":
            super().handle_starttag(tag, attrs)

        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.enlaces.append(href)

        if tag == "h1" and not self.fin_h1:
            self.primer_h1 = True

    def handle_endtag(self, tag):

        if tag != "header":
            super().handle_endtag(tag)

        if tag == "h1" and self.primer_h1:
            self.primer_h1 = False
            self.fin_h1 = True

    def handle_data(self, data):

        super().handle_data(data)

        if self.primer_h1 and not self.ocultos:
            self.h1.append(data)


def ficha(html):

    p = Ficha()
    p.feed(html)
    return p


def fecha_cierre(s):

    patron = (
        r"abierto hasta (?:el )?(\d{1,2}) de ("
        + "|".join(MESES)
        + r") de (\d{4})"
    )

    m = re.search(patron, s)

    if not m:
        return None

    try:
        return date(
            int(m[3]),
            MESES.index(m[2]) + 1,
            int(m[1])
        ).isoformat()

    except ValueError:
        return None


def idioma_visible(s):

    langs = (
        r"(?:espanol|ingles|english|spanish|"
        r"portugues|portuguese|frances|french)"
    )

    patron = (
        r"(?:disponible en|idiomas?|languages?)"
        r"\s*:?\s*("
        + langs
        + r"(?:\s*(?:,|y|e|and|/)\s*"
        + langs
        + r")*)"
    )

    m = re.search(patron, s)

    if not m:
        return ""

    return " e ".join(
        dict.fromkeys(
            v.idioma(x)
            for x in re.findall(langs, m[1])
            if v.idioma(x)
        )
    )


def tema_de(titulo, descripcion, categorias):

    patrones = dict(v.PATRONES_TEMA)

    patrones["Inteligencia Artificial"] += (
        r"|\b(ia|ai|chatbots?)\b"
    )

    patrones["Marketing digital"] += (
        r"|\b(hubspot crm|leads|conversion|crm)\b"
    )

    patrones["Sostenibilidad"] += (
        r"|\b(ecological|ecologia|ecosistemas?|"
        r"ecosystems?|conservacion|conservation|"
        r"sostenible)\b"
    )

    for s in (
        v.texto(titulo),
        v.texto(titulo + " " + descripcion)
    ):

        temas = [
            t for t in categorias
            if t in patrones
            and re.search(patrones[t], s)
        ]

        if len(temas) == 1:
            return temas[0]

        if (
            "Marketing digital" in temas
            and "Inteligencia Artificial" in temas
            and "marketing" in v.texto(titulo)
        ):
            return "Marketing digital"

    return ""


def politica(fuente):

    fid = fuente["id"]

    if fid not in POLITICA_CACHE:

        html, _, error = v.descargar(
            POLITICAS[fid],
            fuente
        )

        POLITICA_CACHE[fid] = (
            ""
            if error
            else v.texto(
                " ".join(ficha(html).partes)
            )
        )

    return POLITICA_CACHE[fid]


def evaluar(html, item, fuente, url):

    estado, datos, motivos = v.evaluar(
        html, item, fuente, url
    )

    if estado in ("archivado", "cerrado"):
        return estado, datos, motivos

    fid = fuente["id"]

    if fid not in (
        "GEN-005", "SOS-002",
        "IA-002", "SOS-001"
    ):
        return estado, datos, motivos

    if not re.fullmatch(
        RUTAS[fid],
        urlsplit(url).path.rstrip("/")
    ):
        return estado, datos, motivos

    p = ficha(html)

    titulo = v.limpiar(" ".join(p.h1))

    s = v.texto(" ".join(p.partes))

    principal = v.texto(
        " ".join(p.partes[:120])
    )

    descripcion = v.limpiar(
        p.meta.get("description")
        or p.meta.get("og:description")
        or datos.get("descripcion")
    )

    descripcion = v.limpiar(
        re.sub(r"<[^>]+>", " ", descripcion)
    )

    tema = tema_de(
        titulo,
        descripcion,
        fuente.get("categorias", [])
    )

    idioma = (
        datos.get("idioma")
        or idioma_visible(principal)
    )

    vence = None
    condicion = ""
    certificado = False
    evidencia = []

    if (
        not titulo
        or not tema
        or v.hay(principal, v.PRUEBA)
    ):
        return "revision", datos, motivos + [
            "Ficha, tema o alcance gratuito no confirmado"
        ]

    # SANTANDER OPEN ACADEMY

    if fid == "GEN-005":

        vence = fecha_cierre(principal)

        if vence and vence < v.hoy():
            return "cerrado", datos, [
                "La fecha de inscripcion ya vencio"
            ]

        if not idioma:

            for parte in p.partes[:120]:

                if re.fullmatch(
                    r"(?:espanol|ingles|portugues|frances)"
                    r"(?:\s*,\s*(?:espanol|ingles|"
                    r"portugues|frances))*",
                    v.texto(parte)
                ):

                    idioma = " e ".join(
                        v.idioma(x.strip())
                        for x in v.texto(parte).split(",")
                    )

                    break

        if (
            vence
            and "acceso directo con registro" in principal
            and "empezar ahora" in principal
            and v.hay(principal, r"\bcurso gratuito\b")
            and "certificado (al terminar el curso)" in principal
        ):

            condicion = "Gratis con certificado"
            certificado = True

            evidencia = [
                "Acceso directo, gratuidad, certificado "
                "y fecha de cierre confirmados"
            ]

    # ACADEMIA BID

    elif fid == "SOS-002":

        if (
            "inscripcion abierta" in principal
            and "abierto ahora" in principal
            and v.hay(
                principal,
                r"costo\s*:\s*gratuito"
            )
            and v.hay(
                principal,
                r"(?:otorga|recibiras) una credencial digital del bid"
            )
        ):

            condicion = "Gratis con credencial digital"

            evidencia = [
                "Inscripcion abierta, costo gratuito "
                "y credencial digital del BID"
            ]

    # MICROSOFT LEARN

    elif fid == "IA-002":

        pol = politica(fuente)

        if (
            "ruta de aprendizaje" in principal
            and v.hay(
                principal,
                r"\d+\s+modulos"
            )
            and "aprendizaje en microsoft learn es totalmente gratuito" in pol
            and not v.hay(
                s,
                r"(?:suscripcion|subscription).{0,55}"
                r"(?:azure|de pago|paid)|"
                r"azure.{0,55}(?:suscripcion|subscription)"
            )
        ):

            idioma = "Español"
            condicion = "Gratis sin certificado"

            evidencia = [
                "Ruta publica y politica oficial de "
                "aprendizaje gratuito. No incluye "
                "certificacion profesional"
            ]

    # LEARNING FOR NATURE

    elif fid == "SOS-001":

        pol = politica(fuente)

        if (
            v.hay(
                pol,
                r"todo en learning for nature es 100\s*%\s*gratuito"
            )
            and "certificados" in pol
            and v.hay(
                principal,
                r"sign in to enroll|inscribirse|inscribete"
            )
            and v.hay(
                principal,
                r"certificates available|certificados disponibles"
            )
        ):

            condicion = "Gratis con certificado"
            certificado = True

            evidencia = [
                "Inscripcion, certificado y politica "
                "oficial de gratuidad confirmados"
            ]

    if not condicion or not idioma:

        return "revision", datos, motivos + [
            "Condiciones especificas no confirmadas"
        ]

    duracion = re.search(
        r"(\d+(?:[.,]\d+)?)\s*"
        r"(?:hora\(s\)|horas?|hours?)\b",
        principal
    )

    nivel = re.search(
        r"\b(principiante|intermedio|avanzado|"
        r"todos los niveles|nivel basico|beginner)\b",
        principal
    )

    datos.update(
        titulo=titulo,
        url=url,
        proveedor=fuente["nombre"],
        tema=tema,
        idioma=idioma,
        gratuidad=condicion,
        certificado_incluido=certificado,
        vence_el=vence,
        descripcion=descripcion[:240] or (
            "Consulta el temario y las condiciones "
            "de acceso en la ficha oficial."
        ),
        duracion=(
            duracion[1] + " horas"
            if duracion else datos.get("duracion")
        ),
        nivel=(
            nivel[1].capitalize()
            if nivel else datos.get("nivel")
        )
    )

    if fid == "SOS-002":
        datos["credencial_digital_incluida"] = True

    return "aprobado", datos, evidencia


def descubrir(fuentes, anteriores):

    directos = {
        v.clave_url(v.normalizar(c["url"])): c
        for c in anteriores
        if v.normalizar(c.get("url"))
    }

    errores = []

    for fid, catalogo in CATALOGOS.items():

        fuente = v.fuente_de(catalogo, fuentes)

        if not fuente or fuente["id"] != fid:
            continue

        urls = list(SEMILLAS.get(fid, []))

        html, final, error = v.descargar(
            catalogo,
            fuente
        )

        if error:

            errores.append({
                "fuente": fuente["nombre"],
                "error": error
            })

        else:

            urls.extend(
                urljoin(final, href)
                for href in ficha(html).enlaces
            )

        for url in urls:

            url = v.normalizar(url)

            if not url or not v.dominio_valido(
                url,
                fuente["dominio"]
            ):
                continue

            if not re.fullmatch(
                RUTAS[fid],
                urlsplit(url).path.rstrip("/")
            ):
                continue

            clave = v.clave_url(url)

            if clave not in directos:

                directos[clave] = {
                    "id": "DIR-" + hashlib.sha256(
                        url.encode()
                    ).hexdigest()[:16],
                    "url": url,
                    "fuente": fuente["nombre"]
                }

    return list(directos.values()), errores


def seleccionar(grupo, limite, resultados, fuentes):

    colas = {}

    ordenados = sorted(
        grupo,
        key=lambda x: resultados.get(
            v.normalizar(x["url"]), {}
        ).get("fecha", "")
    )

    for c in ordenados:

        fuente = v.fuente_de(
            c["url"],
            fuentes
        )

        k = (
            fuente["id"]
            if fuente
            else urlsplit(c["url"]).hostname
        )

        colas.setdefault(k, []).append(c)

    salida = []

    while len(salida) < limite and any(colas.values()):

        for cola in colas.values():

            if cola and len(salida) < limite:
                salida.append(cola.pop(0))

    return salida


def ejecutar(limite, publicar):

    fuentes = v.leer(v.FUENTES)["fuentes"]

    for f in list(fuentes):

        if f["id"] == "SOS-002" and f.get("habilitada"):

            fuentes.append({
                **f,
                "dominio": "knowledge.iadb.org"
            })

    previo = v.leer(
        v.REPORTE,
        {"resultados": []}
    )

    resultados = {
        r["url"]: r
        for r in previo.get("resultados", [])
        if r.get("url")
    }

    anteriores = dict(resultados)

    catalogo = v.leer(v.CATALOGO)

    existentes = catalogo["cursos"]

    directos, errores = descubrir(
        fuentes,
        previo.get("candidatos_directos", [])
    )

    vistos = {
        v.clave_url(v.normalizar(c["url"]))
        for c in existentes
        if v.normalizar(c.get("url"))
    }

    def pendientes(grupo):

        salida = []

        for c in grupo:

            url = v.normalizar(c.get("url"))

            if url and v.clave_url(url) not in vistos:

                vistos.add(v.clave_url(url))

                salida.append(c)

        return salida

    d = pendientes(directos)

    h = pendientes(
        v.leer(v.HALLAZGOS)["candidatos"]
    )

    elegidos = seleccionar(
        d,
        limite * 2 // 3,
        resultados,
        fuentes
    )

    elegidos += seleccionar(
        h,
        limite - len(elegidos),
        resultados,
        fuentes
    )

    elegidos += seleccionar(
        [c for c in d if c not in elegidos],
        limite - len(elegidos),
        resultados,
        fuentes
    )

    revisados = []

    for publicado, grupo in (
        (True, existentes),
        (False, elegidos)
    ):

        for c in grupo:

            try:

                url = v.normalizar(c.get("url"))

                fuente = v.fuente_de(
                    url,
                    fuentes
                )

                r = {
                    "url": url,
                    "id_hallazgo": (
                        c.get("id_hallazgo")
                        or c.get("id")
                    ),
                    "fecha": v.hoy(),
                    "publicado": publicado
                }

                if not fuente:

                    r.update(
                        estado="revision",
                        motivos=[
                            "Fuente no habilitada"
                        ]
                    )

                else:

                    html, final, error = v.descargar(
                        url,
                        fuente
                    )

                    if error:

                        r.update(
                            estado=(
                                "no_encontrado"
                                if error in (
                                    "HTTP 404",
                                    "HTTP 410"
                                )
                                else "no_verificado"
                            ),
                            motivos=[error]
                        )

                    else:

                        estado, datos, motivos = evaluar(
                            html,
                            c,
                            fuente,
                            final
                        )

                        r.update(
                            estado=estado,
                            datos=datos,
                            motivos=motivos,
                            fuente=fuente["nombre"]
                        )

            except (
                ValueError,
                TypeError,
                OSError,
                RecursionError
            ) as e:

                r = {
                    "url": c.get("url"),
                    "fecha": v.hoy(),
                    "publicado": publicado,
                    "estado": "no_verificado",
                    "motivos": [type(e).__name__]
                }

            resultados[r["url"]] = r

            revisados.append(r)

            print(r["estado"], r["url"])

    retirados = previo.get("retirados", [])

    altas, bajas = (
        v.incorporar(
            catalogo,
            revisados,
            anteriores,
            retirados
        )
        if publicar
        else (0, 0)
    )

    if altas:

        fechas = {
            v.clave_url(
                v.normalizar(r["datos"]["url"])
            ): r["datos"].get("vence_el")
            for r in revisados
            if not r["publicado"]
            and r["estado"] == "aprobado"
        }

        for c in catalogo["cursos"]:

            if (
                c.get("id")
                and "-AUTO-" in c["id"]
                and c.get("fecha_incorporacion") == v.hoy()
            ):

                clave = v.clave_url(
                    v.normalizar(c["url"])
                )

                if clave in fechas:
                    c["vence_el"] = fechas[clave]

    resumen = {}

    for r in revisados:

        estado = r["estado"]

        resumen[estado] = resumen.get(
            estado, 0
        ) + 1

    resumen.update(
        cursos_incorporados=altas,
        cursos_retirados=bajas,
        candidatos_aprobables=sum(
            not r["publicado"]
            and r["estado"] == "aprobado"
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

    v.guardar(
        v.REPORTE,
        {
            "version": 2,
            "fecha": v.hoy(),
            "modo": (
                "publicacion"
                if publicar
                else "vista_previa"
            ),
            "resumen": resumen,
            "resultados": list(resultados.values()),
            "retirados": retirados,
            "candidatos_directos": directos,
            "errores_catalogos": errores
        }
    )

    if altas or bajas:
        v.guardar(v.CATALOGO, catalogo)

    print("\n## Verificacion por fuentes")

    print(
        f"Candidatos directos acumulados: {len(directos)}"
    )

    print(
        f"Candidatos evaluados: {len(elegidos)}"
    )

    print(
        f"Cursos publicados comprobados: {len(existentes)}"
    )

    for k, valor in sorted(resumen.items()):
        print(f"- {k}: {valor}")

    for error in errores:
        print("- Catalogo no accesible: " + str(error))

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
        default=60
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
