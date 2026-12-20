"""Completa la distancia de las carreras que no la traen, abriendo su propia ficha (si el robots.txt de la web lo permite).
Lo leído se recuerda en datos/distancias-fichas.json: cada día solo se abren las fichas nuevas y, cada DIAS_REPASO días,
las que aún no la decían. De la página solo se guardan los kilómetros, también en la caché."""
from __future__ import annotations

import json
import urllib.robotparser
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from nucleo import distancias, red
from nucleo.clasificacion import recorridos_elitechip
from nucleo.modelo import Carrera

RECUERDO = Path(__file__).resolve().parents[1] / "datos" / "distancias-fichas.json"
DIAS_REPASO = 7
MAX_FICHAS = 500
# Sus fichas ya se leen enteras en su lector (o su web no tiene una página por carrera).
_NO = {"rockthesport", "sportmaniacs", "circuitos", "anunciadas"}


def leer(contenido: bytes, url: str) -> list[float]:
    try:
        pagina = contenido.decode("utf-8")
    except UnicodeDecodeError:
        pagina = contenido.decode("cp1252", "replace")
    if urlparse(url).netloc == "www.elitechip.net":
        return distancias.juntar([r["km"] for r in recorridos_elitechip(pagina)
                                  if r["km"] and r["km"] >= 2.5 and not distancias.es_infantil_o_marcha(r["nombre"])])
    return distancias.de_pagina(pagina)


def _permitida(url: str, robots: dict) -> bool:
    web = urlparse(url)
    if web.netloc not in robots:
        r = urllib.robotparser.RobotFileParser()
        try:
            r.parse(red.descargar(f"{web.scheme}://{web.netloc}/robots.txt", intentos=1).decode("utf-8", "replace").splitlines())
        except Exception as error:  # noqa: BLE001 — sin robots.txt (404) no hay prohibición; con otro fallo, no se lee
            if "404" in str(error):
                r.parse([])
            else:
                r.disallow_all = True
        robots[web.netloc] = r
    return robots[web.netloc].can_fetch(red.USER_AGENT, url)


def _bajar(url: str) -> list[float]:
    # El «#» separa esta copia de la caché de la que guarda el lector de esa web; no se envía al servidor.
    return json.loads(red.descargar(url + "#distancias", intentos=1, recortar=lambda b: json.dumps(leer(b, url)).encode()))


def completar(carreras: list[Carrera], hoy: date, *, bajar: Callable[[str], list[float]] = _bajar,
              permitida: Callable[[str, dict], bool] = _permitida, ruta: Path = RECUERDO, maximo: int = MAX_FICHAS) -> dict:
    recuerdo: dict = json.loads(ruta.read_text()) if ruta.exists() else {}
    # Una dirección que comparten varias carreras es un listado, no una ficha.
    veces = Counter(f.url for c in carreras for f in [c.fuente, *c.otras_fuentes])
    robots: dict = {}
    fallos: Counter = Counter()
    usadas, completadas, abiertas = set(), 0, 0
    for c in carreras:
        if c.distancias_km:
            continue
        for f in [c.fuente, *c.otras_fuentes]:
            if f.id in _NO or veces[f.url] > 1 or not f.url.startswith("http"):
                continue
            r = recuerdo.get(f.url)
            web = urlparse(f.url).netloc
            if (not r or (not r["km"] and (hoy - date.fromisoformat(r["visto"])).days >= DIAS_REPASO)) \
                    and abiertas < maximo and fallos[web] < 3:
                try:
                    if permitida(f.url, robots):
                        abiertas += 1
                        r = {"km": bajar(f.url), "visto": hoy.isoformat()}
                        recuerdo[f.url] = r
                except Exception:  # noqa: BLE001 — una ficha rota no para la pasada
                    fallos[web] += 1
            if r:
                usadas.add(f.url)
                if r["km"]:
                    c.distancias_km = list(r["km"])
                    completadas += 1
                    break
    ruta.write_text(json.dumps({u: recuerdo[u] for u in sorted(usadas)}, ensure_ascii=False, indent=0))
    return {"abiertas": abiertas, "completadas": completadas, "sin_distancia": sum(not c.distancias_km for c in carreras)}

