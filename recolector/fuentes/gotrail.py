"""GoTrail (gotrail.run): calendario de carreras por montaña, trail y cross de España. `calendario-montana/espana`
(y `?page=N`, 20 por página, ordenadas por fecha) trae un JSON-LD `ItemList` de `SportsEvent` con nombre, fecha,
localidad (`addressLocality`), comunidad (`addressRegion`), coordenadas y una descripción con las distancias.
La provincia sale del municipio (INE). Se leen páginas hasta pasar de la fecha límite. robots.txt solo prohíbe
`?period=`, `/demo-`, `/go/` y los mapas (`/xx/map/`)."""
from __future__ import annotations

import json
import re
from datetime import date
from typing import Callable

from nucleo import normalizar as nz
from nucleo.modelo import Carrera, Fuente

ID = "gotrail"
URL = "https://gotrail.run/calendario-montana/espana"
MAX_PAGINAS = 60
_KM = re.compile(r"(\d{1,3}(?:[.,]\d{1,3})?)\s*(?:km|kil[oó]metros)\b", re.I)


def pagina(n: int) -> str:
    return URL if n <= 1 else f"{URL}?page={n}"


def eventos(contenido: bytes | str) -> list[dict]:
    html = contenido.decode("utf-8", "replace") if isinstance(contenido, bytes) else contenido
    salida = []
    for bloque in re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S):
        try:
            datos = json.loads(bloque)
        except json.JSONDecodeError:
            continue
        if isinstance(datos, dict) and datos.get("@type") == "ItemList":
            salida += [i.get("item") for i in datos.get("itemListElement", []) if isinstance(i.get("item"), dict)]
    return salida


def distancias(descripcion: str) -> list[float]:
    """«distancias de 10 km, 21 km y 31 km» → [10, 21, 31]; sin desniveles ni metros sueltos."""
    kms = [float(x.replace(",", ".")) for x in _KM.findall(descripcion or "")]
    return sorted(set(k for k in kms if 0.5 <= k <= 300)) or nz.distancias_del_nombre(descripcion or "")


def leer_evento(ev: dict) -> tuple[Carrera | None, str | None]:
    nombre = nz.nombre((ev.get("name") or "").strip())
    direccion = (ev.get("location") or {}).get("address") or {}
    if nz.clave(direccion.get("addressCountry")) not in ("espana", "spain", "es"):
        return None, f"fuera de España: {nombre}"
    if "EventCancelled" in str(ev.get("eventStatus", "")):
        return None, f"cancelada: {nombre}"
    try:
        fecha = date.fromisoformat((ev.get("startDate") or "")[:10])
    except ValueError:
        return None, f"sin fecha: {nombre}"
    a_pie, modalidad = nz.clasificar(nombre)
    if not a_pie:
        return None, f"no es a pie: {nombre}"
    municipio = nz.municipio_espana(direccion.get("addressLocality"))
    if not municipio:
        return None, f"sin provincia (municipio «{direccion.get('addressLocality')}»): {nombre}"
    url = ev.get("url") or URL
    c = Carrera(nombre=nombre, fecha=fecha, fuente=Fuente(ID, url), poblacion=municipio[0], provincia=municipio[1],
                modalidad=modalidad, distancias_km=distancias(ev.get("description") or "") or
                nz.distancias_del_nombre(nombre))
    geo = (ev.get("location") or {}).get("geo") or {}
    try:
        c.coords = (float(geo["latitude"]), float(geo["longitude"]))
    except (KeyError, TypeError, ValueError):
        pass
    return c, None


def leer(descargar: Callable[[str], bytes], *, hasta: date) -> tuple[list[Carrera], list[str]]:
    carreras, descartes, vistos = [], [], set()
    for n in range(1, MAX_PAGINAS + 1):
        evs = eventos(descargar(pagina(n)))
        for ev in evs:
            if ev.get("url") in vistos:
                continue
            vistos.add(ev.get("url"))
            c, motivo = leer_evento(ev)
            (carreras.append(c) if c else descartes.append(motivo))
        if not evs or all((ev.get("startDate") or "9999")[:10] > hasta.isoformat() for ev in evs[-3:]):
            break
    return [c for c in carreras if c.fecha <= hasta], descartes
