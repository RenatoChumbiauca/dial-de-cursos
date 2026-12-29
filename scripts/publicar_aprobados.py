"""Aplica las decisiones marcadas en un aviso (issue) de cursos por aprobar.

Lee el texto del aviso por la entrada estandar. Solo usa los identificadores
marcados; los datos de cada curso salen de data/propuestas.json.
"""
import argparse
import re
import sys

import verificar_cursos as v
from proponer_cursos import PROPUESTAS

MARCA = re.compile(r"^\s*- \[( |x|X)\].*<!--(pub|ret):([\w-]+)-->\s*$", re.M)


def ficha_catalogo(propuesta, ids):
    c = {k: x for k, x in propuesta["curso"].items() if k != "por_confirmar"}
    base = v.TEMAS[c["tema"]] + "-" + propuesta["id"].removeprefix("PRO-")
    if base in ids:
        raise ValueError("ID repetido: " + base)
    return {
        "id": base, **c,
        "perfil_sugerido": "Profesional",
        "fecha_incorporacion": v.hoy(),
        "ultima_verificacion": v.hoy(),
        "origen": "Búsqueda automática y aprobación editorial",
        "senales": 1,
        "fuentes_de_senal": [propuesta["fuente"]],
        "puntaje_calidad": "medio",
        "verificado_en_pagina": True,
        "es_prueba": False,
        "id_hallazgo": propuesta["id"],
    }


def aplicar(texto, catalogo, registro):
    decisiones = {(tipo, i): m != " " for m, tipo, i in MARCA.findall(texto)}
    if not decisiones and "No hay cursos nuevos por aprobar" not in texto:
        raise ValueError("El aviso no contiene cursos reconocibles.")

    retirar = {i for (tipo, i), si in decisiones.items() if tipo == "ret" and si}
    retirados = [c for c in catalogo["cursos"] if c["id"] in retirar]
    cursos = [c for c in catalogo["cursos"] if c["id"] not in retirar]
    ids = {c["id"] for c in cursos}
    urls = {v.clave_url(v.normalizar(c["url"])) for c in cursos}
    # Un curso retirado no debe volver a proponerse.
    for c in retirados:
        registro.setdefault("retirados", []).append(
            {"fecha": v.hoy(), "url": c["url"], "curso": c})

    altas, descartes = [], 0
    for p in registro["propuestas"]:
        si = decisiones.get(("pub", p["id"]))
        if si is None or p["estado"] != "pendiente":
            continue
        p["fecha_decision"] = v.hoy()
        if not si:
            p["estado"] = "descartado"
            descartes += 1
            continue
        p["estado"] = "publicado"
        clave = v.clave_url(v.normalizar(p["curso"]["url"]))
        if clave in urls:
            continue
        nuevo = ficha_catalogo(p, ids)
        cursos.append(nuevo)
        altas.append(nuevo)
        ids.add(nuevo["id"])
        urls.add(clave)

    catalogo["cursos"] = cursos
    if altas or retirados:
        catalogo["ultima_actualizacion"] = v.hoy()
    return altas, descartes, retirados


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--vista-previa", action="store_true")
    o = a.parse_args()
    catalogo = v.leer(v.CATALOGO)
    registro = v.leer(PROPUESTAS)
    try:
        altas, descartes, retirados = aplicar(sys.stdin.read(), catalogo, registro)
    except ValueError as e:
        raise SystemExit(str(e))
    if not o.vista_previa:
        v.guardar(v.CATALOGO, catalogo)
        v.guardar(PROPUESTAS, registro)
    print(f"Publicados: {len(altas)} · Descartados: {descartes} · "
          f"Retirados: {len(retirados)} · Total en la web: {len(catalogo['cursos'])}")
    for c in altas:
        print("- " + c["titulo"])
