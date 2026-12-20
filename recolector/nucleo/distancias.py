"""Distancias (y deporte) que las fichas de RockTheSport y Sportmaniacs publican fuera del JSON-LD.

RockTheSport: etiquetas junto al organizador («Running/Atletismo», «10KM», «Media Maratón»), nombres de las tarifas
(«ADULTO 5K») y, si no hay nada de eso, la descripción. Sportmaniacs: la distancia de cada inscripción
(`event-distance`). No cuentan las pruebas infantiles ni las marchas. `jsonld.recortar` deja el resultado en una etiqueta
<meta>, para no guardar la página entera."""
from __future__ import annotations

import html as _html
import json
import re

META = "racebell-ficha"
_KM = re.compile(r"(?<![\d.,:/+-])(\d{1,3}(?:[.,]\d{1,3})?)\s*(?:kms?|k|kil[oó]metros|quil[oò]metres)\b(?!\s*/\s*h)", re.I)
_NO_CUENTA = re.compile(r"infantil|ni[ñn][oa]s?\b|\bkids?\b|peque|menor|alev[ií]n|benjam|chupet|marcha|caminata|caminad|camina\b|andarin|"
                        r"sender|n[oó]rdic|nordic|lista de espera|circuito? complet|relevo|ciclis|\bbici|\bbtt\b|\bmtb\b|gravel", re.I)
_MEDIA = re.compile(r"\b(?:media|medio|mitja|mitjana|meia)\s+marat", re.I)
_MARATON = re.compile(r"(?<!ultra)(?<!ultra )(?<!eco)\bmarat[oó]n?\b", re.I)
# En un texto libre solo vale el kilómetro que se dice de la carrera, no el de un avituallamiento o un corte.
_FRASE = re.compile(r"\b(?:distancias?|recorridos?|recorregut|carreras?|cursa|circuito|trazado|prueba|trail|cross|correr|recorrer\w*|"
                    r"longitud|total)\b[^.;:\n]{0,45}?[:(]?[^.;:\n]{0,20}?$", re.I)
_FRASE_NO = re.compile(r"avituall|punto|corte|desnivel|cada|primer|[uú]ltim|\ba (?:unos |solo |tan solo )?$|autob|aparca|desde el|hasta el|en el km", re.I)


def _texto(trozo: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<!--.*?-->", "", re.sub(r"<br\s*/?>|</p>|</li>", ". ", trozo)))).strip()


def _limpio(trozo: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _texto(trozo))).strip()


def de_texto(texto: str) -> list[float]:
    """«10K OFICIAL» → [10]; «Media Maratón» → [21.097]. Nada si es infantil o marcha."""
    if _NO_CUENTA.search(texto):
        return []
    kms = [float(x.replace(",", ".")) for x in _KM.findall(texto)]
    if _MEDIA.search(texto):
        kms.append(21.097)
    elif _MARATON.search(texto):
        kms.append(42.195)
    return [k for k in kms if 2.5 <= k <= 250]


def es_infantil_o_marcha(nombre: str) -> bool:
    return bool(_NO_CUENTA.search(nombre))


def juntar(*listas: list[float]) -> list[float]:
    """Une de más a menos exacta: «30km» de una etiqueta no se añade si la tarifa ya dice 32."""
    salida: list[float] = []
    for lista in listas:
        # Las de una misma lista son distancias distintas aunque se parezcan («10K» y «9K trail»), salvo
        # que sean la misma dicha dos veces («9,45» y «9,5»).
        nuevas: list[float] = []
        for k in lista:
            if not any(abs(k - s) <= 0.08 * s for s in salida) and not any(abs(k - n) <= 0.025 * n for n in nuevas):
                nuevas.append(k)
        salida += nuevas
    return sorted(set(salida))


def _de_descripcion(texto: str) -> list[float]:
    salida = []
    for m in _KM.finditer(texto):
        antes = texto[max(0, m.start() - 70):m.start()]
        if _FRASE.search(antes) and not _FRASE_NO.search(antes) and not _NO_CUENTA.search(texto[max(0, m.start() - 70):m.end() + 25]):
            salida.append(float(m[1].replace(",", ".")))
    return [k for k in salida if 2.5 <= k <= 250]


# Nombre de una prueba en una ficha cualquiera: lo que va entre «salida» y su tarifa, delante de un precio…
_ROTULOS = [re.compile(x, re.I) for x in (
    r"\d\d:\d\d salida ([^.·€]{2,70}(?:[.,]\d[^.·€]{0,20})?)", r"([^.·€]{2,60}(?:[.,]\d[^.·€]{0,20})?) expand_more",
    r"([^.·€]{2,60}(?:[.,]\d[^.·€]{0,20})?) · Salida", r"([^.·€:]{2,60}(?:[.,]\d[^.·€:]{0,20})?)(?::| Completa)? \d{1,3}[.,]\d\d ?€",
    r"([^.·€]{0,20}\bDistancia ?: ?\d[^·€]{2,12})")]
_METROS = re.compile(r"(?<![\d.,])(\d{1,2})[.,]?(\d{3})\.? ?(?:m|mts?|metros|metres)\b\.?", re.I)


def _metros_a_km(texto: str) -> str:
    """«5.250 metros» → «5.25 km» (las de menos de 1.000 m no interesan)."""
    return _METROS.sub(lambda m: f"{int(m[1] + m[2]) / 1000:g} km", texto)


def de_pagina(pagina: str) -> list[float]:
    """Distancias de la ficha de una carrera en una web cualquiera: las de sus pruebas o, si no, las de las frases que
    hablan de la carrera. Ante la duda, nada."""
    t = _metros_a_km(_limpio(re.sub(r"<(script|style|nav|footer|header|select)\b.*?</\1>", " ", pagina, flags=re.S | re.I)))
    rotulos = juntar([k for patron in _ROTULOS for x in patron.findall(t) for k in de_texto(x)])
    # Más de seis no es una carrera: es un listado.
    km = rotulos or juntar(_de_descripcion(t))
    return km if len(km) <= 6 else []


def de_rockthesport(pagina: str, descripcion: str = "") -> dict:
    sin_js = re.sub(r"<script.*?</script>", "", pagina, flags=re.S)
    organiza = re.search(r"<h3[^>]*>\s*Organiza\s*</h3>", sin_js)
    deporte, etiquetas = [], []
    if organiza:
        # La última fila de etiquetas antes de «Organiza»: el deporte (con un color para cada uno) y sus distancias.
        fila = sin_js[:organiza.start()].rpartition('<div class="flex flex-wrap gap-2">')[2]
        marcas = [_limpio(x) for x in re.findall(r"<span[^>]*>(.*?)</span>", fila, re.S)] if len(fila) < 3000 else []
        deporte, etiquetas = marcas[:1], marcas[1:]
    tarifas = []
    if "Inscripción y Tarifas" in sin_js:
        trozo = sin_js[sin_js.index("Inscripción y Tarifas"):]
        piezas = [p for p in (_limpio(x) for x in re.split(r"<[^>]+>", re.sub(r"<!--.*?-->", "", trozo))) if p]
        # El nombre de una tarifa es lo que hay justo antes de su precio.
        tarifas = [piezas[i - 1] for i, p in enumerate(piezas) if i and re.match(r"(€\s?\d|\d+(?:[.,]\d+)?\s?€)", p)]
    km = juntar([k for t in tarifas for k in de_texto(t)], [k for e in etiquetas for k in de_texto(e)])
    return {"deporte": deporte, "km": km or juntar(_de_descripcion(_limpio(descripcion)))}


def de_sportmaniacs(pagina: str) -> dict:
    km = []
    for titulo, dist in re.findall(r'class="event-title">(.*?)<div class="extra-info">.*?class="event-distance">(.*?)</span>\s*</div>', pagina, re.S):
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*km", _limpio(dist))
        if m and not _NO_CUENTA.search(_limpio(titulo)):
            km.append(float(m[1].replace(",", ".")))
    return {"deporte": [], "km": sorted({k for k in km if 2.5 <= k <= 250})}


def de_ficha(pagina: str) -> dict:
    """Lo que dejó `recortar` o, con la página entera, lo que se lee de ella."""
    m = re.search(rf"<meta name=\"{META}\" content='([^']*)'>", pagina)
    if m:
        return json.loads(_html.unescape(m[1]))
    if "event-distance" in pagina:
        return de_sportmaniacs(pagina)
    if "web.rockthesport.com" in pagina:
        d = re.search(r'"description":\s*("(?:[^"\\]|\\.)*")', pagina)
        try:
            descripcion = json.loads(d[1], strict=False) if d else ""
        except json.JSONDecodeError:
            descripcion = ""
        return de_rockthesport(pagina, descripcion)
    return {"deporte": [], "km": []}


def etiqueta(pagina: str) -> str:
    datos = de_ficha(pagina)
    if not datos["deporte"] and not datos["km"]:
        return ""
    return f"<meta name=\"{META}\" content='{_html.escape(json.dumps(datos, ensure_ascii=False))}'>"


_OTRO_DEPORTE = re.compile(r"ciclismo|triat|triath|duat|duath|nata|patin|motor|h[ií]pic|remo|pirag|esqu", re.I)
_CORRER = re.compile(r"running|atletismo|trail|marcha|obst|cross|orienta", re.I)
_NOMBRE_A_PIE = re.compile(r"silvestre|carrera (?:popular|solidaria|de navidad|del pavo)|cursa|\btrail|marat[oó]|\bcross\b|running|\b\d+ ?k\b", re.I)


def otro_deporte(deporte: list[str], nombre: str) -> bool:
    """La propia ficha dice que es bici, triatlón o natación (y el nombre no dice lo contrario)."""
    return bool(deporte) and any(_OTRO_DEPORTE.search(d) for d in deporte) and not any(_CORRER.search(d) for d in deporte) \
        and not _NOMBRE_A_PIE.search(nombre)
