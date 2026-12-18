"""Recoge las clasificaciones oficiales públicas de las carreras ya corridas (datos/carreras.json → «pasadas»).

Escribe un archivo por carrera y un índice en datos/clasificaciones/, que NO está en git: se publica en Cloudflare Pages
y de ahí lo descarga la app. Las de hace más de DIAS_REPASO días no se vuelven a pedir a su web: se copian de lo ya
publicado. Cada web se lee solo si su robots.txt lo permite.

    python clasificaciones.py [--max N] [--sin-publicado]

CLASIFICACIONES_RETIRADOS (secreto): quien pide no salir, como JSON [["id de la carrera", "Nombre Apellidos"], …].
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from nucleo.clasificacion import Modalidad, a_dict, elitechip, limpio, recorridos_elitechip, sesca
from nucleo.red import USER_AGENT, descargar

DATOS = Path(__file__).with_name("datos")
SALIDA = DATOS / "clasificaciones"
PUBLICADO = "https://racebell-datos.pages.dev/clasificaciones/"
DIAS_REPASO = 7
POR_PAGINA = 500
MAX_PAGINAS = 60


def pagina(url: str) -> str:
    return descargar(url).decode("utf-8", "replace")


def leer_elitechip(url: str) -> list[Modalidad]:
    salida = []
    for r in recorridos_elitechip(pagina(url)):
        items: list[dict] = []
        for n in range(1, MAX_PAGINAS + 1):
            trozo = json.loads(pagina(f"https://www.elitechip.net/api/competitions/{r['competicion']}/results?idRoute={r['id']}"
                                      f"&page={n}&itemsPage={POR_PAGINA}&source=classification&query=&type=0")).get("items") or []
            items += trozo
            if len(trozo) < POR_PAGINA:
                break
        salida.append(Modalidad(r["nombre"], r["km"], elitechip(items)))
    return salida


def leer_sesca(url: str) -> list[Modalidad]:
    carrera = int(parse_qs(urlparse(url).query)["idCarrera"][0])
    indice = pagina(url)
    eventos = sorted({int(e) for e in re.findall(rf"clasificacion-listado/\?idCarrera={carrera}&(?:amp;|#0?38;)?evento=(\d+)", indice)})
    salida = []
    for e in eventos:
        lista = pagina(f"https://crono.sesca.es/carrera-clasificacion-listado/?idCarrera={carrera}&evento={e}")
        titulos = [limpio(h) for h in re.findall(r"<h[1-5][^>]*>(.*?)</h[1-5]>", lista, re.S)]
        nombre = next((h for h in reversed(titulos) if h and h != "Clasificación"), "") if len(eventos) > 1 else ""
        salida.append(Modalidad(nombre, None, sesca(lista)))
    return salida


LECTORES = {"www.elitechip.net": leer_elitechip, "crono.sesca.es": leer_sesca}
# Lo que lee cada lector, para comprobarlo en el robots.txt de su web.
RUTAS = {"www.elitechip.net": ["/es/competiciones/x/clasificacion", "/api/competitions/1/results?idRoute=1"],
         "crono.sesca.es": ["/carrera/carrera-clasificacion/?idCarrera=1", "/carrera-clasificacion-listado/?idCarrera=1&evento=1"]}


def permitida(web: str) -> bool:
    robots = urllib.robotparser.RobotFileParser()
    robots.parse(pagina(f"https://{web}/robots.txt").splitlines())
    return all(robots.can_fetch(USER_AGENT, f"https://{web}{r}") for r in RUTAS[web])


def ya_publicado(archivo: str) -> dict | None:
    try:
        peticion = urllib.request.Request(PUBLICADO + quote(archivo), headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(peticion, timeout=30) as r:
            return json.loads(r.read())
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None


def quitar(datos: dict, nombres: set[str]) -> dict:
    i = datos["campos"].index("nombre")
    for m in datos["modalidades"]:
        m["corredores"] = [c for c in m["corredores"] if c[i].casefold() not in nombres]
    datos["modalidades"] = [m for m in datos["modalidades"] if m["corredores"]]
    return datos


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=None, help="como mucho, cuántas carreras leer de su web")
    ap.add_argument("--sin-publicado", action="store_true", help="no mirar lo ya publicado")
    a = ap.parse_args()

    retirados: dict[str, set[str]] = {}
    for carrera, nombre in json.loads(os.environ.get("CLASIFICACIONES_RETIRADOS") or "[]"):
        retirados.setdefault(carrera, set()).add(nombre.casefold())

    pasadas = json.loads((DATOS / "carreras.json").read_text("utf-8"))["pasadas"]
    publicado = {} if a.sin_publicado else (ya_publicado("indice.json") or {})
    shutil.rmtree(SALIDA, ignore_errors=True)
    SALIDA.mkdir(parents=True)

    permisos: dict[str, bool] = {}
    indice, leidas, fallos = {}, 0, 0
    for p in pasadas:
        r = p.get("resultados") or {}
        web = urlparse(r.get("url") or "").netloc
        if r.get("tipo") != "carrera" or web not in LECTORES:
            continue
        datos = None
        if p["id"] in publicado and (date.today() - date.fromisoformat(p["fecha"])).days > DIAS_REPASO:
            datos = ya_publicado(f"{p['id']}.json")
        if datos is None and (a.max is None or leidas < a.max):
            leidas += 1
            try:
                if web not in permisos:
                    permisos[web] = permitida(web)
                    if not permisos[web]:
                        print(f"{web}: su robots.txt no lo permite; no se lee")
                if permisos[web]:
                    datos = a_dict(web, r["url"], LECTORES[web](r["url"]))
            except Exception as error:  # una web rota no para a las demás
                fallos += 1
                permisos.setdefault(web, False)
                print(f"FALLO {p['id']}: {type(error).__name__}: {error}")
            # Si hoy falla o sale vacía, sigue valiendo la de ayer.
            if not (datos and datos["modalidades"]) and p["id"] in publicado:
                datos = ya_publicado(f"{p['id']}.json")
        if not datos:
            continue
        datos = quitar(datos, retirados.get(p["id"], set()))
        if not datos["modalidades"]:
            print(f"sin publicar aún: {p['id']}")
            continue
        (SALIDA / f"{p['id']}.json").write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), "utf-8")
        indice[p["id"]] = [len(m["corredores"]) for m in datos["modalidades"]]
        print(f"{p['id']}: " + ", ".join(f"{m['nombre'] or 'única'} {len(m['corredores'])}" for m in datos["modalidades"]))
    (SALIDA / "indice.json").write_text(json.dumps(indice, ensure_ascii=False), "utf-8")
    print(f"{len(indice)} clasificaciones, {sum(map(sum, indice.values()))} corredores, {fallos} fallos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
