"""Busca cursos gratuitos y prepara propuestas para que una persona las apruebe.

No publica nada. Guarda las fichas en data/propuestas.json y escribe el texto
del aviso (issue de GitHub) donde se marcan los cursos que deben publicarse.
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from html import unescape
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import verificar_cursos as v
from verificar_fuentes import tema_de

PROPUESTAS = v.RAIZ / "data/propuestas.json"
MANUALES = v.RAIZ / "data/candidatos_manuales.json"
TEMAS = list(v.TEMAS)
MAXIMO_XML = 20_000_000

NIVELES = {
    "beginner": "Inicial", "principiante": "Inicial",
    "intermediate": "Intermedio", "intermedio": "Intermedio",
    "advanced": "Avanzado", "avanzado": "Avanzado",
    "introductory": "Inicial",
}

# Microsoft: solo rutas para negocio y educacion, no para perfiles tecnicos.
ROLES_NEGOCIO = {"business-user", "business-owner", "business-leader"}
MS_EXCLUIR = (
    r"dynamics|power platform|power automate|ai builder|outlook|intune|"
    r"security|seguridad|administra|agent 365|business central|"
    r"extensibilidad|educacion especial|capacite a sus recursos"
)
# BID: cursos de uso interno o sobre normas propias del banco.
BID_EXCLUIR = (
    r"financiados por el bid|proyectos bid|norma de desempeno|"
    r"marco de politica ambiental|hidrobid|hydrobid"
)
# edX: temas que se buscan en la direccion del curso.
EDX_TEMAS = re.compile(
    r"(?:^|-)(marketing|mercadotecnia|social-media|redes-sociales|branding|"
    r"brands?|marca|seo|advertising|publicidad|consumidor|consumer|"
    r"storytelling|sostenib\w*|sustentab\w*|sustainab\w*|circular|climate|"
    r"cambio-climatico|climatico|esg|inteligencia-artificial|ia|generative|"
    r"generativa|chatgpt|ecommerce|e-commerce|comercio-electronico|"
    r"transformacion-digital|digital-transformation|ai-for|ai-in|"
    r"ai-strategy)(?:-|$)"
)
# En ingles solo se aceptan estas instituciones.
EDX_INSTITUCIONES = (
    r"harvard|oxford|stanford|columbia|imperial college|london school of eco|"
    r"edinburgh|hong kong|delft|babson|davidson|dartmouth|sdg academy|"
    r"\bibm\b|microsoft|\bgoogle$"
)
EDX_EXCLUIR = (
    r"python|java|langchain|\brag\b|fine-tuning|\bllms?\b|developing|"
    r"software|coding|\bapi\b|azure|\baws\b|cloud|data (?:engineering|science|"
    r"analytics)|cybersecurity|engineering|architecture|electronics|housing|"
    r"construction|aviation|arctic|antarctica|health|hospital|medtech|"
    r"\bbanks?\b|banking|chinese|childhood|carbon capture|agents|"
    r"model foundations|cientific|algoritmos|deuda|divida|"
    r"precios al consumidor|sistemas alimentarios|architectural|heating|"
    r"movimiento humano|application development|built environment|"
    r"climate-neutral|valoracion y venta"
)
EDX_INGLES_UTIL = (
    r"marketing|brand|consumer|business|leader|executive|strategy|strategies|"
    r"introduction|everyone|productivity|everyday|responsible|foundations|"
    r"fundamentals|essentials|corporate|circular economy|packaging|esg|"
    r"entrepreneurship|action plan|risks and opportunities|careers"
)
MARKETING_AFIN = (
    r"consumidor|\bmarca\b|omnicanal|storytelling|retail|"
    r"transformacion digital"
)
DIAS_REPASO = 60  # lo descartado en edX se vuelve a mirar pasado este plazo

FAO_CATEGORIAS = [51]  # Cambio climatico, adaptacion y mitigacion (es)


def identificador(url):
    return "PRO-" + hashlib.sha256(
        "|".join(v.clave_url(v.normalizar(url))).encode()
    ).hexdigest()[:12].upper()


def bajar(url, limite=MAXIMO_XML):
    """Descarga un indice o catalogo si robots.txt lo permite."""
    if not v.permiso_robots(url):
        raise ValueError("robots.txt no permite la consulta")
    pedido = Request(url, headers={
        "User-Agent": v.AGENTE, "Accept": "*/*", "Accept-Language": "es"
    })
    with urlopen(pedido, timeout=60) as r:
        return r.read(limite).decode("utf-8", "replace")


def pagina(url, dominio):
    html, final, error = v.descargar(url, {"dominio": dominio})
    if error:
        return None, final, error
    ficha = v.Ficha()
    ficha.feed(html)
    return ficha, final, None


def minutos(n):
    n = int(n or 0)
    if not n:
        return None
    h, m = divmod(n, 60)
    return " ".join(x for x in (f"{h} h" if h else "", f"{m} min" if m else "") if x)


def resumir(s, largo=240):
    s = v.limpiar(re.sub(r"<[^>]+>", " ", unescape(s or "")))
    if len(s) <= largo:
        return s
    corte = s[:largo]
    punto = corte.rfind(". ")
    if punto > 80:
        return corte[:punto + 1]
    return corte.rsplit(" ", 1)[0].rstrip(",;:") + "…"


def curso(**datos):
    base = {
        "subcategoria": None, "idioma": "Español", "nivel": None,
        "duracion": None, "certificado_incluido": False, "vence_el": None,
        "por_confirmar": [],
    }
    base.update(datos)
    base["url"] = v.normalizar(base["url"])
    return base


def microsoft():
    datos = json.loads(bajar(
        "https://learn.microsoft.com/api/catalog/"
        "?locale=es-es&type=learningPaths"
    ))
    for r in datos["learningPaths"]:
        titulo = v.limpiar(r.get("title"))
        if (
            "artificial-intelligence" not in r.get("subjects", [])
            or "beginner" not in r.get("levels", [])
            or not ROLES_NEGOCIO & set(r.get("roles", []))
            or re.search(MS_EXCLUIR, v.texto(titulo))
        ):
            continue
        yield curso(
            titulo=titulo,
            url=r["url"].split("?")[0],
            proveedor="Microsoft Learn",
            tema="Inteligencia Artificial",
            nivel="Inicial",
            duracion=minutos(r.get("duration_in_minutes")),
            gratuidad="Gratis sin certificado",
            descripcion=resumir(r.get("summary")),
        )


def bid(conocidas):
    xml = bajar("https://knowledge.iadb.org/sitemap.xml")
    urls = sorted({
        u for u in re.findall(r"<loc>\s*(.*?)\s*</loc>", xml)
        if "/es/curso/" in u
    })
    if not urls:
        raise ValueError("El indice del BID no contiene cursos")
    leidas = 0
    for url in urls:
        if v.clave_url(v.normalizar(url)) in conocidas:
            continue
        ficha, final, error = pagina(url, "knowledge.iadb.org")
        if error:
            continue
        leidas += 1
        titulo = v.limpiar(" ".join(ficha.titulos))
        # La ficha termina donde empiezan los cursos relacionados.
        cuerpo = v.texto(" ".join(ficha.partes)).split(
            "ruta de aprendizaje sugerida virtual")[0]
        if (
            not titulo
            or re.search(BID_EXCLUIR, v.texto(titulo))
            or not re.search(r"costo\s*:\s*gratuito", cuerpo)
            or "inscripcion abierta" not in cuerpo
            or "abierto ahora" not in cuerpo
            or not re.search(r"disponible en\s*:.{0,40}espanol", cuerpo)
        ):
            continue
        descripcion = ficha.meta.get("description", "")
        tema = tema_de(titulo, descripcion, TEMAS)
        if not tema:
            continue
        horas = re.search(r"(\d+(?:[.,]\d+)?)\s*hora\(s\)", cuerpo)
        nivel = re.search(r"nivel\s*:\s*(principiante|intermedio|avanzado)", cuerpo)
        credencial = "otorga una credencial digital del bid" in cuerpo
        yield curso(
            titulo=titulo, url=final, tema=tema,
            proveedor="Banco Interamericano de Desarrollo (BID)",
            nivel=NIVELES[nivel[1]] if nivel else None,
            duracion=(
                None if not horas
                else "1 hora" if horas[1] == "1" else f"{horas[1]} horas"
            ),
            gratuidad=(
                "Gratis con credencial digital" if credencial
                else "Gratis sin certificado"
            ),
            descripcion=resumir(descripcion),
        )
    if urls and not leidas and not conocidas:
        raise ValueError("No se pudo leer ninguna ficha del BID")


def fao(conocidas):
    encontrados = {}
    for categoria in FAO_CATEGORIAS:
        html = bajar(
            "https://elearning.fao.org/course/index.php"
            f"?categoryid={categoria}&lang=es&perpage=100"
        )
        for numero in re.findall(r"/course/view\.php\?id=(\d+)", html):
            encontrados[numero] = (
                f"https://elearning.fao.org/course/view.php?id={numero}"
            )
    if not encontrados:
        raise ValueError("El catalogo de FAO no mostro cursos")
    for url in encontrados.values():
        if v.clave_url(v.normalizar(url)) in conocidas:
            continue
        ficha, final, error = pagina(url, "elearning.fao.org")
        if error:
            continue
        titulo = v.limpiar(ficha.meta.get("og:title"))
        cuerpo = v.texto(" ".join(ficha.partes))
        if re.search(r"ex-act|inventario nacional", v.texto(titulo)):
            continue
        # Se descartan las fichas que no estan escritas en espanol.
        if not titulo or not re.search(
            r"este curso|publico beneficiario|aprenderas", cuerpo
        ):
            continue
        # La metadescripcion de FAO pierde las tildes; se usa el texto visible.
        visible = next((
            x for x in ficha.partes
            if len(x) > 60 and x != titulo and not x.startswith("Curso:")
        ), "")
        yield curso(
            titulo=titulo, url=url, tema="Sostenibilidad",
            proveedor="Academia de la FAO",
            gratuidad="Gratis",
            descripcion=resumir(visible),
            por_confirmar=[
                "acceso gratuito", "duración",
                "si entrega insignia o certificado",
            ],
        )


def es_espanol(s):
    return len(re.findall(
        r"\b(?:el|los|las|una|para|con|del|curso|aprende|como)\b", v.texto(s)
    )) >= 3


def ficha_edx(ficha, url):
    """Devuelve el curso si es gratuito, abierto y util; si no, None."""
    datos = next((
        d for d in v.objetos(ficha.jsonld)
        if v.es_curso(d) and d.get("isAccessibleForFree") is True
    ), None)
    if not datos:
        return None
    visible = v.texto(" ".join(ficha.partes[:220]))
    ofertas = [o for o in datos.get("offers", []) if isinstance(o, dict)]
    if (
        v.hay(visible, v.ARCHIVADO) or v.hay(visible, v.CERRADO)
        or not any(o.get("category") in ("Free", "Partially Free") for o in ofertas)
    ):
        return None
    titulo = v.limpiar(datos.get("name")).rstrip(".")
    simple = v.texto(titulo)
    descripcion = resumir(datos.get("description"), 200)
    proveedor = v.nombre(datos.get("provider"))
    espanol = es_espanol(titulo + " " + (datos.get("description") or ""))
    if re.search(EDX_EXCLUIR, simple):
        return None
    if not espanol and (
        not re.search(EDX_INSTITUCIONES, v.texto(proveedor))
        or not re.search(EDX_INGLES_UTIL, simple)
        or datos.get("educationalLevel") == "Advanced"
    ):
        return None
    tema = tema_de(titulo, descripcion, TEMAS)
    if not tema and re.search(MARKETING_AFIN, simple):
        tema = "Marketing digital"
    if not tema:
        return None
    precio = next((o["price"] for o in ofertas if o.get("price")), None)
    semanas = re.fullmatch(r"P(\d+)W", datos.get("timeRequired") or "")
    return curso(
        titulo=titulo, url=url, tema=tema,
        proveedor=f"{proveedor} - edX",
        idioma="Español" if espanol else "Inglés",
        nivel=NIVELES.get(v.texto(datos.get("educationalLevel"))),
        duracion=(
            None if not semanas else
            "1 semana" if semanas[1] == "1" else f"{semanas[1]} semanas"
        ),
        gratuidad="Gratis para auditar",
        descripcion=descripcion + (
            f" Certificado opcional: USD {precio:g}." if precio
            else " No incluye certificado gratuito."
        ),
    ), datos.get("totalHistoricalEnrollment") or 0


def edx(conocidas, revisadas):
    xml = bajar("https://www.edx.org/sitemap.xml")
    urls = sorted({
        u for u in re.findall(r"<loc>\s*(.*?)\s*</loc>", xml)
        if re.search(r"edx\.org/learn/[^/]+/[^/]+$", u)
        and EDX_TEMAS.search(u.rsplit("/", 1)[1])
        and "/codesignal" not in u
    })
    if not urls:
        raise ValueError("El indice de edX no contiene cursos")
    limite = (date.fromisoformat(v.hoy()) - timedelta(days=DIAS_REPASO)).isoformat()
    encontrados, leidas, errores = [], 0, 0
    for url in urls:
        if (
            v.clave_url(v.normalizar(url)) in conocidas
            or revisadas.get(url, "") > limite
        ):
            continue
        ficha, _, error = pagina(url, "edx.org")
        if error:
            errores += 1
            if errores > 15 and not leidas:
                raise ValueError(f"edX no responde: {error}")
            continue
        leidas += 1
        resultado = ficha_edx(ficha, url)
        if resultado:
            encontrados.append(resultado)
        else:
            revisadas[url] = v.hoy()
    # Primero los que tienen mas personas inscritas.
    encontrados.sort(key=lambda x: -x[1])
    for c, _ in encontrados:
        yield c


def manuales(_):
    """Cursos anotados a mano: plataformas que el sistema no puede leer."""
    for c in v.leer(MANUALES, {"cursos": []})["cursos"]:
        yield curso(**c)


def problemas(c):
    faltan = [
        k for k in ("titulo", "url", "tema", "proveedor", "gratuidad", "descripcion")
        if not c.get(k)
    ]
    if c.get("tema") not in v.TEMAS:
        faltan.append("tema")
    return faltan


def reunir(conocidas, titulos, revisadas):
    """Los titulos largos repetidos se omiten: suelen ser el mismo curso."""
    nuevas, avisos, vistas = [], [], set(conocidas)
    fuentes = [
        ("Lista manual", manuales), ("Microsoft Learn", lambda _: microsoft()),
        ("BID", bid), ("FAO", fao),
        ("edX", lambda c: edx(c, revisadas)),
    ]
    for nombre, leer in fuentes:
        total = 0
        try:
            for c in leer(conocidas):
                clave = v.clave_url(c["url"]) if c["url"] else None
                titulo = v.texto(c["titulo"])
                if (
                    not clave or clave in vistas or problemas(c)
                    or (len(titulo) > 25 and titulo in titulos)
                ):
                    continue
                vistas.add(clave)
                titulos.add(titulo)
                nuevas.append({
                    "id": identificador(c["url"]), "estado": "pendiente",
                    "fecha_propuesta": v.hoy(), "fuente": nombre, "curso": c,
                })
                total += 1
        except Exception as e:  # una fuente caida no detiene a las demas
            avisos.append(f"{nombre}: {type(e).__name__}: {e}")
        print(f"{nombre}: {total} propuestas nuevas")
    return nuevas, avisos


def revisar_publicados(cursos):
    """Senala publicados que ya no existen. Nunca los retira por su cuenta."""
    alertas = []
    for c in cursos:
        url = v.normalizar(c.get("url"))
        if not url:
            alertas.append((c, "enlace no válido"))
            continue
        ficha, _, error = pagina(url, urlsplit(url).hostname)
        if error in ("HTTP 404", "HTTP 410"):
            alertas.append((c, "la página ya no existe"))
        elif c.get("vence_el") and date.fromisoformat(c["vence_el"]) < date.fromisoformat(v.hoy()):
            alertas.append((c, "venció la fecha de inscripción"))
        elif ficha:
            cuerpo = v.texto(" ".join(ficha.partes[:220]))
            if v.hay(cuerpo, v.ARCHIVADO):
                alertas.append((c, "figura como archivado"))
            elif v.hay(cuerpo, v.CERRADO):
                alertas.append((c, "inscripción cerrada"))
    return alertas


def alternar(propuestas):
    """Intercala las fuentes para que un lote no salga todo del mismo sitio."""
    colas = {}
    for x in propuestas:
        colas.setdefault(x["fuente"], []).append(x)
    salida = []
    while any(colas.values()):
        salida += [cola.pop(0) for cola in colas.values() if cola]
    return salida


def elegir(pendientes, limite, publicados, max_ingles=3):
    """Prioriza el tema con menos cursos publicados y limita los de ingles."""
    cuenta = {t: sum(c.get("tema") == t for c in publicados) for t in TEMAS}
    colas = {
        t: alternar([p for p in pendientes if p["curso"]["tema"] == t])
        for t in TEMAS
    }
    lote, ingles = [], 0
    while len(lote) < limite:
        antes = len(lote)
        for t in sorted(TEMAS, key=cuenta.get):
            i = next((
                n for n, x in enumerate(colas[t])
                if ingles < max_ingles or x["curso"]["idioma"] != "Inglés"
            ), None)
            if i is None or len(lote) >= limite:
                continue
            elegido = colas[t].pop(i)
            ingles += elegido["curso"]["idioma"] == "Inglés"
            lote.append(elegido)
        if len(lote) == antes:
            break
    return lote


def plano(s):
    """Texto externo sin caracteres que alteren el formato del aviso."""
    s = re.sub(r"[\[\]<>`|*_#]", " ", s or "")
    return v.limpiar(s.replace("@", "(a)"))


def redactar(lote, alertas, avisos, pendientes):
    p = [
        "Marca los cursos que quieres publicar y **cierra este aviso**. "
        "Los marcados se publican en unos minutos; los demás se descartan "
        "y no vuelven a aparecer.",
        "",
        "Para dejar todo para otro momento, ciérralo con "
        "**Close as not planned**: no se publica ni se descarta nada.",
        "",
    ]
    for tema in TEMAS:
        grupo = [x for x in lote if x["curso"]["tema"] == tema]
        if not grupo:
            continue
        p += [f"## {tema}", ""]
        for x in grupo:
            c = x["curso"]
            datos = " · ".join(plano(d) for d in (
                c["proveedor"], c["nivel"], c["duracion"],
                c["idioma"], c["gratuidad"]) if d)
            p.append(f"- [ ] **[{plano(c['titulo'])}]({c['url']})** <!--pub:{x['id']}-->")
            p.append(f"  {datos}")
            p.append(f"  {plano(c['descripcion'])}")
            if c.get("por_confirmar"):
                p.append("  ⚠️ Confirma en la ficha: "
                         + ", ".join(plano(d) for d in c["por_confirmar"]) + ".")
        p.append("")
    if not lote:
        p += ["No hay cursos nuevos por aprobar esta semana.", ""]
    if alertas:
        p += ["## Publicados con problemas", "",
              "Marca los que quieras **retirar** de la web.", ""]
        for c, motivo in alertas:
            p.append(f"- [ ] Retirar: **{plano(c['titulo'])}** "
                     f"({motivo}) — {c['url']} <!--ret:{c['id']}-->")
        p.append("")
    if avisos:
        p += ["## Fuentes que fallaron", ""] + [f"- {plano(a)}" for a in avisos] + [""]
    p.append(f"Quedan {pendientes - len(lote)} cursos en espera para próximos avisos.")
    return "\n".join(p) + "\n"


def ejecutar(limite, aviso, guardar, max_ingles=3):
    catalogo = v.leer(v.CATALOGO)["cursos"]
    registro = v.leer(PROPUESTAS, {"version": 1, "propuestas": []})
    conocidas = {
        v.clave_url(v.normalizar(u)) for u in
        [c.get("url") for c in catalogo]
        + [x["curso"]["url"] for x in registro["propuestas"]]
        + [x["url"] for x in registro.get("retirados", [])]
        if v.normalizar(u)
    }
    titulos = {
        v.texto(t) for t in [c.get("titulo") for c in catalogo]
        + [x["curso"]["titulo"] for x in registro["propuestas"]]
    }
    nuevas, avisos = reunir(
        conocidas, titulos, registro.setdefault("revisadas_edx", {}))
    registro["propuestas"] += nuevas
    registro["ultima_actualizacion"] = v.hoy()
    pendientes = [
        x for x in registro["propuestas"]
        if x["estado"] == "pendiente"
        and (x["curso"].get("vence_el") or "9999") >= v.hoy()
    ]
    lote = elegir(pendientes, limite, catalogo, max_ingles)
    alertas = revisar_publicados(catalogo)
    texto = redactar(lote, alertas, avisos, len(pendientes))
    if guardar:
        v.guardar(PROPUESTAS, registro)
    if aviso:
        with open(aviso, "w", encoding="utf-8") as f:
            f.write(texto)
    print(f"\nNuevas: {len(nuevas)} · En espera: {len(pendientes)} · "
          f"En este aviso: {len(lote)} · Alertas: {len(alertas)} · "
          f"Fuentes con error: {len(avisos)}\n")
    print(texto)
    return 0


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--limite", type=int, default=10)
    a.add_argument("--aviso", help="archivo donde guardar el texto del aviso")
    a.add_argument("--max-ingles", type=int, default=3)
    a.add_argument("--vista-previa", action="store_true")
    o = a.parse_args()
    sys.exit(ejecutar(o.limite, o.aviso, not o.vista_previa, o.max_ingles))
