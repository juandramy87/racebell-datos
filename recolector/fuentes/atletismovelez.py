"""Club Atletismo Vélez (Vélez-Málaga, Málaga): organiza la Media Maratón de Vélez-Málaga, la Carrera Urbana de Torre
del Mar, la San Silvestre y el Trail Arenas Bentomiz. Su página `atletismovelez.es/carreras/` (WordPress + Elementor)
lista las «Próximas» como `article` con el título y un extracto que empieza por la fecha («… · 21 de febrero de
2027» o «1 mayo 2027»). La ficha de cada una da la hora y las distancias en la cabecera. robots.txt lo permite
(solo prohíbe /wp-admin/ y el carrito)."""
from __future__ import annotations

import re
from datetime import date
from typing import Callable

from bs4 import BeautifulSoup

from nucleo import normalizar as nz
from nucleo.modelo import Carrera, Fuente

ID = "atletismovelez"
URL = "https://atletismovelez.es/carreras/"
_MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
          "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
_FECHA = re.compile(r"\b(\d{1,2})(?: de)? (enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|"
                    r"octubre|noviembre|diciembre)(?: de)? (20\d\d)\b", re.I)
_HORA = re.compile(r"\b(\d{1,2})[.:](\d{2})\s*h", re.I)
_KM = re.compile(r"\b(\d{1,3}(?:[.,]\d{1,3})?)\s?(?:km|k)\b", re.I)


def fecha(texto: str) -> date | None:
    m = _FECHA.search(texto or "")
    return date(int(m.group(3)), _MESES[m.group(2).lower()], int(m.group(1))) if m else None


def _poblacion(nombre: str) -> tuple[str, str]:
    """Pueblo de Málaga que aparezca en el nombre («Trail Arenas Bentomiz» → Arenas); si no, Vélez-Málaga."""
    palabras = re.findall(r"[\wÁÉÍÓÚÑáéíóúñ-]+", nombre)
    for n in (3, 2, 1):
        for i in range(len(palabras) - n + 1):
            candidato = " ".join(palabras[i:i + n])
            hallado = nz.municipio_espana(candidato)
            if hallado and hallado[1] == "Málaga" and nz.clave(hallado[0]) == nz.clave(candidato) and len(candidato) > 3:
                return hallado
    return "Vélez-Málaga", "Málaga"


def proximas(contenido: bytes | str) -> list[tuple[str, str, str]]:
    """[(url, título, extracto)] de la pestaña «Próximas»."""
    sopa = BeautifulSoup(contenido, "html.parser")
    salida = []
    for art in sopa.find_all("article"):
        enlace = art.select_one(".elementor-post__title a[href]") or art.select_one("h2 a[href], h3 a[href]")
        if not enlace:
            continue
        extracto = art.select_one(".elementor-post__excerpt")
        salida.append((enlace["href"], " ".join(enlace.get_text(" ").split()),
                       " ".join(extracto.get_text(" ").split()) if extracto else ""))
    return salida


def cabecera(contenido: bytes | str, caracteres: int = 700) -> str:
    """Primeras líneas del texto de la ficha (fecha, hora y distancias de la carrera)."""
    sopa = BeautifulSoup(contenido, "html.parser")
    for x in sopa(["script", "style", "nav", "header", "footer", "title"]):
        x.decompose()
    return " ".join(sopa.get_text(" ").split())[:caracteres]


def leer(contenido: bytes | str, *, descargar_ficha: Callable[[str], bytes] | None = None
         ) -> tuple[list[Carrera], list[str]]:
    carreras, descartes = [], []
    for url, titulo, extracto in proximas(contenido):
        nombre = nz.nombre(re.sub(r"[«»\"]", "", titulo).strip())
        a_pie, modalidad = nz.clasificar(nombre)
        if not a_pie:
            descartes.append(f"no es a pie: {nombre}")
            continue
        texto = cabecera(descargar_ficha(url)) if descargar_ficha else ""
        dia = fecha(extracto) or fecha(texto)
        if not dia:
            descartes.append(f"sin fecha: {nombre}")
            continue
        poblacion, provincia = _poblacion(nombre)
        hora = _HORA.search(texto)
        kms = sorted(set(float(k.replace(",", ".")) for k in _KM.findall(texto) if 0.1 <= float(k.replace(",", ".")) <= 200))
        carreras.append(Carrera(nombre=nombre, fecha=dia, fuente=Fuente(ID, url), poblacion=poblacion,
                                provincia=provincia, modalidad=modalidad, url_inscripcion=url,
                                hora=f"{int(hora.group(1)):02d}:{hora.group(2)}" if hora else None,
                                distancias_km=kms or nz.distancias_del_nombre(nombre)))
    return carreras, descartes
