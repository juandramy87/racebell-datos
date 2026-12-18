"""Club de Atletismo Carmona Páez (clubcarmonapaez.com/calendario): carreras de la Bahía de Cádiz y alrededores, también las
que se inscriben en plataformas que no se pueden leer. Robots permite todo; solo se baja el calendario.

Su provincia no es de fiar (pone «Cádiz» en Sevilla o Ronda): se saca del municipio."""
from __future__ import annotations

import re
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from nucleo import normalizar as nz
from nucleo.modelo import Carrera, Fuente

ID = "carmonapaez"
URL = "https://www.clubcarmonapaez.com/calendario"


def leer(contenido: bytes | str) -> tuple[list[Carrera], list[str]]:
    sopa = BeautifulSoup(contenido, "html.parser")
    carreras, descartes, vistas = [], [], set()
    for ficha in sopa.select("article.cp-carrera-mensual[data-fecha]"):
        enlace, titulo = ficha.find("a", href=True), ficha.select_one(".cp-carrera-titulo")
        if not enlace or not titulo:
            continue
        url = urljoin(URL, enlace["href"])
        if url in vistas:
            continue
        vistas.add(url)
        nombre = nz.nombre(titulo.get_text(" ", strip=True))
        try:
            fecha = date.fromisoformat(ficha["data-fecha"])
        except ValueError:
            descartes.append(f"sin fecha: {nombre}")
            continue
        a_pie, modalidad = nz.clasificar(nombre)
        if not a_pie:
            descartes.append(f"no es a pie: {nombre}")
            continue
        lugar = ficha.select_one(".cp-carrera-ubicacion")
        partes = [x.strip() for x in re.split(r"·|\n", lugar.get_text("\n", strip=True) if lugar else "") if x.strip() and x.strip() != "📍"]
        municipio = nz.municipio_espana(partes[0]) if partes else None
        if not municipio:
            # Sin municipio claro no se sabe ni la provincia (la suya no vale): mejor no publicarla.
            descartes.append(f"lugar sin identificar: {nombre} ({' · '.join(partes)})")
            continue
        carreras.append(Carrera(nombre=nombre, fecha=fecha, fuente=Fuente(ID, url), poblacion=municipio[0], provincia=municipio[1],
                                modalidad=modalidad, distancias_km=nz.distancias_del_nombre(nombre)))
    return carreras, descartes
