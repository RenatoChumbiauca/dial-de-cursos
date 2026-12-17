import argparse
import json
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo

from depurar_hallazgos import normalizar, clave_url

RAIZ = Path(__file__).resolve().parents[1]
CATALOGO = RAIZ / "data" / "cursos.json"
REVISION = RAIZ / "data" / "verificaciones.json"
HALLAZGOS = RAIZ / "logs" / "hallazgos_depurados.json"

TEMAS = {
    "Marketing digital": "MKT",
    "Inteligencia Artificial": "IA",
    "Sostenibilidad": "SOS"
}


def leer(ruta):
    return json.loads(ruta.read_text(encoding="utf-8"))


def ejecutar(publicar):
    hoy = datetime.now(ZoneInfo("America/Lima")).date()
    catalogo = leer(CATALOGO)
    revision = leer(REVISION)
    hallazgos = leer(HALLAZGOS)

    fecha = date.fromisoformat(revision["fecha_verificacion"])
    vigencia = int(revision["validez_dias"])

    if vigencia < 1 or not 0 <= (hoy - fecha).days < vigencia:
        raise SystemExit(
            "La revisión está vencida o su fecha es inválida."
        )

    condiciones = revision["condiciones_comunes"]

    candidatos = {
        c["id"]: c for c in hallazgos["candidatos"]
    }

    existentes = catalogo["cursos"]

    urls = {
        clave_url(normalizar(c["url"]))
        for c in existentes if normalizar(c["url"])
    }

    ids = {c["id"] for c in existentes}
    nuevos = []
    omitidos = 0
    errores = []

    for v in revision["verificaciones"]:

        if v["estado"] != "aprobado":
            omitidos += 1
            continue

        origen = candidatos.get(v["id"])
        url = normalizar(v["url"])
        tema = v["tema"]

        if (
            not origen
            or not url
            or url != normalizar(origen["url"])
            or tema not in TEMAS
        ):
            errores.append(
                "Hallazgo incompatible: " + v["id"]
            )
            continue

        if clave_url(url) in urls:
            omitidos += 1
            continue

        id_curso = (
            TEMAS[tema] + "-" +
            v["id"].removeprefix("HAL-")
        )

        if id_curso in ids:
            errores.append("ID repetido: " + id_curso)
            continue

        idioma = v.get(
            "idioma", condiciones["idioma"]
        )

        gratuidad = v.get(
            "gratuidad", condiciones["gratuidad"]
        )

        certificado = v.get(
            "certificado_incluido",
            condiciones["certificado_incluido"]
        )

        if (
            gratuidad != "Gratis para auditar"
            or certificado is not False
        ):
            errores.append(
                "Condiciones no compatibles: " + v["id"]
            )
            continue

        curso = {
            "id": id_curso,
            "titulo": v["titulo"],
            "proveedor": v["proveedor"],
            "url": url,
            "tema": tema,
            "subcategoria": v["subcategoria"],
            "idioma": idioma,
            "nivel": v["nivel"],
            "duracion": v["duracion"],
            "gratuidad": gratuidad,
            "perfil_sugerido": "Profesional",
            "descripcion": (
                "Acceso gratuito en modalidad de auditoría, "
                "por tiempo limitado. No incluye certificado."
            ),
            "fecha_incorporacion": hoy.isoformat(),
            "ultima_verificacion": fecha.isoformat(),
            "origen": "Búsqueda automática y revisión editorial",
            "senales": 1,
            "fuentes_de_senal": ["Ficha oficial del proveedor"],
            "puntaje_calidad": "medio",
            "vence_el": None,
            "verificado_en_pagina": True,
            "es_prueba": False,
            "id_hallazgo": v["id"]
        }

        nuevos.append(curso)
        urls.add(clave_url(url))
        ids.add(id_curso)

    if errores:
        for error in errores:
            print(error)

        raise SystemExit(
            "Publicación cancelada: revisar inconsistencias."
        )

    print(f"Cursos existentes: {len(existentes)}")
    print(f"Nuevos cursos aprobados: {len(nuevos)}")
    print(f"Registros omitidos: {omitidos}")

    if not publicar:
        print("Vista previa: no se modificaron archivos.")
        return

    if not nuevos:
        print("No hay cursos nuevos para incorporar.")
        return

    catalogo["cursos"] = existentes + nuevos
    catalogo["ultima_actualizacion"] = hoy.isoformat()

    temporal = CATALOGO.with_suffix(".tmp")

    temporal.write_text(
        json.dumps(
            catalogo,
            ensure_ascii=False,
            indent=2
        ) + "\n",
        encoding="utf-8"
    )

    temporal.replace(CATALOGO)

    print(f"Cursos incorporados: {len(nuevos)}")
    print(f"Total del catálogo: {len(catalogo['cursos'])}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--publicar", action="store_true")
    args = parser.parse_args()
    ejecutar(args.publicar)
