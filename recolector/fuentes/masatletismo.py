"""Masatletismo Inscripciones (Córdoba, Sevilla y alrededores): `masatletismoinscripciones.com/carreras` (Next.js con el
HTML ya pintado). Cada tarjeta `a[href^=/carreras/<id>]` es una prueba (una carrera puede tener varias: adultos,
menores, senderismo…). La tarjeta no trae año ni provincia: se abre la ficha, que muestra «Fecha» («27 de diciembre
de 2026»), «Hora», «Provincia», «Localidad» y «Distancia». robots.txt solo prohíbe /admin/, /api/, /pago/ y /mi-cuenta/.
Se quitan senderismo, nordic walking, dorsales 0, carreras solo de menores y las híbridas."""
from __future__ import annotations

import re
from datetime import date
from typing import Callable
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from nucleo import normalizar as nz
from nucleo.modelo import Carrera, Fuente

ID = "masatletismo"
URL = "https://www.masatletismoinscripciones.com/carreras"
_MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
          "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
_FECHA = re.compile(r"(\d{1,2}) de (\w+) de (\d{4})")
_FUERA = re.compile(r"senderis|nordic|dorsal 0|menores|hybrid|hibrid|hyrox|sub ?(6|8|10|12|18) ", re.I)


def _texto(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def enlaces(contenido: bytes | str) -> list[tuple[str, str]]:
    """[(url de la ficha, título de la tarjeta)] sin repetir."""
    sopa = BeautifulSoup(contenido, "html.parser")
    vistos: dict[str, str] = {}
    for a in sopa.select('a[href^="/carreras/"]'):
        titulo = a.find(["h3", "h4"])
        if titulo:
            vistos.setdefault(urljoin(URL, a["href"]), _texto(titulo.get_text(" ")))
    return list(vistos.items())


def _campos(sopa: BeautifulSoup) -> dict[str, str]:
    """Las cajitas «Fecha / Hora / Provincia / Localidad / Distancia» de la ficha: etiqueta (span) + valor (p)."""
    campos = {}
    for caja in sopa.select("div.rounded-xl"):
        etiquetas = [s.get_text(strip=True) for s in caja.find_all("span")]
        valor = caja.find("p")
        if valor and len(etiquetas) >= 2:
            campos.setdefault(etiquetas[-1].lower(), _texto(valor.get_text(" ")))
    return campos


def distancias(texto: str | None) -> list[float]:
    """«5 KM» → [5]; «6 KM, 4KM Y 2KM» → [2, 4, 6]; «21,400 METROS» → [21.4]; sin desnivel («+600 METROS DE …»)."""
    if not texto:
        return []
    t = re.split(r"\+|desnivel", texto, flags=re.I)[0]
    kms = []
    for num, unidad in re.findall(r"(\d+(?:[.,]\d+)?)\s*(km|kil[oó]metros?|metros|m\b)", t, re.I):
        if unidad.lower().startswith(("km", "kil")):
            kms.append(float(num.replace(",", ".")))
        else:
            kms.append(round(float(num.replace(",", "").replace(".", "")) / 1000, 3))
    return sorted(set(k for k in kms if 0.1 <= k <= 300))


def municipio(texto: str) -> tuple[str, str] | None:
    """«Complejo Rural Montes Comunales Adamuz» → Adamuz; «Plaza de España ( Paseo del Coso ) de Lucena» → Lucena."""
    hallado = nz.municipio_espana(texto)
    if hallado:
        return hallado
    for parte in reversed(re.split(r"[,()\-–.]", texto)):
        palabras = parte.split()
        for n in range(min(4, len(palabras)), 0, -1):
            hallado = nz.municipio_espana(" ".join(palabras[-n:]))
            if hallado:
                return hallado
    return None


def leer_ficha(contenido: bytes | str, url: str) -> tuple[Carrera | None, str | None]:
    sopa = BeautifulSoup(contenido, "html.parser")
    h1 = sopa.find("h1")
    nombre = nz.nombre(_texto(h1.get_text(" ")).strip(' ."')) if h1 else ""
    campos = _campos(sopa)
    m = _FECHA.search(campos.get("fecha", ""))
    if not nombre or not m or m.group(2).lower() not in _MESES:
        return None, f"ficha sin nombre o sin fecha: {url}"
    localidad = campos.get("localidad", "")
    municipio_ = municipio(localidad)
    provincia = nz.provincia(campos.get("provincia")) or (municipio_[1] if municipio_ else None)
    if not provincia:
        return None, f"sin provincia: {nombre}"
    a_pie, modalidad = nz.clasificar(nombre)
    if not a_pie:
        return None, f"no es a pie: {nombre}"
    hora = re.search(r"(\d{1,2})[:.](\d{2})", campos.get("hora", ""))
    c = Carrera(nombre=nombre, fecha=date(int(m.group(3)), _MESES[m.group(2).lower()], int(m.group(1))),
                hora=f"{int(hora.group(1)):02d}:{hora.group(2)}" if hora else None, fuente=Fuente(ID, url),
                poblacion=municipio_[0] if municipio_ else nz.poblacion(localidad.split(",")[-1]),
                provincia=provincia, modalidad=modalidad, url_inscripcion=url,
                distancias_km=distancias(campos.get("distancia")) or nz.distancias_del_nombre(nombre))
    return c, None


def leer(contenido: bytes | str, *, descargar_ficha: Callable[[str], bytes]) -> tuple[list[Carrera], list[str]]:
    carreras, descartes = [], []
    for url, titulo in enlaces(contenido):
        if _FUERA.search(nz.sin_tildes(titulo)) or not nz.clasificar(titulo)[0]:
            descartes.append(f"no es una carrera a pie de adultos: {titulo}")
            continue
        c, motivo = leer_ficha(descargar_ficha(url), url)
        (carreras.append(c) if c else descartes.append(motivo))
    return carreras, descartes
