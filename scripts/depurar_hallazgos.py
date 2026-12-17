import json

from pathlib import Path
from urllib.parse import (
    urlsplit, urlunsplit, parse_qsl, urlencode
)

RAIZ = Path(__file__).resolve().parents[1]

ENTRADA = RAIZ / "logs" / "hallazgos.json"
SALIDA = RAIZ / "logs" / "hallazgos_depurados.json"

RASTREO = {
    "fbclid", "gclid", "msclkid",
    "dclid", "mc_cid", "mc_eid"
}


def normalizar(url):

    if not isinstance(url, str):
        return ""

    try:

        partes = urlsplit(url.strip())
        dominio = (partes.hostname or "").lower()

        if (
            partes.scheme not in ("http", "https")
            or not dominio
            or partes.username
            or partes.password
        ):
            return ""

        ruta = partes.path.rstrip("/") or "/"

        parametros = [
            (nombre, valor)
            for nombre, valor in parse_qsl(
                partes.query,
                keep_blank_values=True
            )
            if not nombre.lower().startswith("utm_")
            and nombre.lower() not in RASTREO
        ]

        if dominio in ("edx.org", "www.edx.org"):

            if ruta.startswith(("/learn/", "/course/")):

                return urlunsplit((
                    "https",
                    "www.edx.org",
                    ruta,
                    "",
                    ""
                ))

        return urlunsplit((
            partes.scheme,
            partes.netloc.lower(),
            ruta,
            urlencode(sorted(parametros)),
            ""
        ))

    except ValueError:
        return ""


def clave_url(url):

    partes = urlsplit(url)
    dominio = partes.netloc.lower()

    if dominio.startswith("www."):
        dominio = dominio[4:]

    return (
        dominio,
        partes.path,
        partes.query
    )


def motivo_descarte(url):

    partes = urlsplit(url)

    if partes.hostname in ("edx.org", "www.edx.org"):

        segmentos = [
            x
            for x in partes.path.split("/")
            if x
        ]

        if segmentos and segmentos[0] == "learn":

            if len(segmentos) < 3:

                return (
                    "Pagina de categoria de edX, "
                    "no ficha individual"
                )

    if partes.path in (
        "/",
        "/learn",
        "/courses",
        "/course",
        "/cursos"
    ):
        return "Pagina general de catalogo"

    return None


def depurar(registro):

    originales = registro.get("candidatos", [])

    vistos = {}
    validables = []
    descartados = []
    duplicados = []

    for item in originales:

        original = item.get("url")
        url = normalizar(original)

        if not url:

            descartados.append({
                "id": item.get("id"),
                "url": original,
                "motivo": "URL invalida"
            })

            continue

        clave = clave_url(url)

        if clave in vistos:

            duplicados.append({
                "id_duplicado": item.get("id"),
                "id_conservado": vistos[clave],
                "url": original
            })

            continue

        vistos[clave] = item.get("id")

        motivo = motivo_descarte(url)

        if motivo:

            descartados.append({
                "id": item.get("id"),
                "url": url,
                "motivo": motivo
            })

            continue

        candidato = dict(item)

        candidato["url"] = url
        candidato["url_original"] = original

        validables.append(candidato)

    return {
        "version": 1,
        "actualizacion_origen": registro.get(
            "ultima_actualizacion"
        ),
        "resumen": {
            "originales": len(originales),
            "duplicados": len(duplicados),
            "descartados": len(descartados),
            "pendientes_verificacion": len(validables)
        },
        "candidatos": validables,
        "duplicados": duplicados,
        "descartados": descartados
    }


def ejecutar():

    if not ENTRADA.exists():

        raise SystemExit(
            "Falta logs/hallazgos.json"
        )

    registro = json.loads(
        ENTRADA.read_text(
            encoding="utf-8"
        )
    )

    resultado = depurar(registro)

    temporal = SALIDA.with_suffix(".tmp")

    temporal.write_text(
        json.dumps(
            resultado,
            indent=2,
            ensure_ascii=False
        ) + "\n",
        encoding="utf-8"
    )

    temporal.replace(SALIDA)

    for clave, valor in resultado["resumen"].items():

        print(f"{clave}: {valor}")


if __name__ == "__main__":

    ejecutar()
