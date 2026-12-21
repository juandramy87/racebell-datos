"""Clasificaciones publicadas en PDF (Cronofinisher, Alcanza tu Meta, federaciones, Avaibook/Cronius/Runvasport…).

Cada cronometrador pone columnas distintas, así que no se adivina por la posición: se busca la fila de cabecera
(«Pos  Dorsal  Nombre  Club  Categoría  Tiempo»), se mide dónde empieza cada columna y cada palabra de las filas
de abajo se reparte a la columna que tiene encima. Después se valida: puestos 1, 2, 3… sin saltos y tiempos que
no bajan. Si un tramo no cuadra, no se publica (mejor sin clasificación que con una mal leída).
"""
from __future__ import annotations

import io
import re
from typing import Optional

from nucleo.clasificacion import Corredor, Modalidad, km_de, limpio, nombre_propio, segundos

# Palabra de cabecera (sin puntos ni tildes, en minúsculas) → campo. Lo que no está aquí es otra columna
# (ritmo, diferencia, parciales…) que se mide para saber dónde acaba la de al lado, pero no se usa.
_CAMPOS = [
    ("puesto_general", r"general|clasgen|posgeneral|pgeneral"),
    ("puesto", r"pos|p|puesto|clas|clasif|clasificacion|pto|pl|plz|plaza|lloc|posicio|posicion|n|no|nº|#|orden|pcarr|pcarrera|pgeneral"),
    ("puesto_categoria", r"pcat|poscat|pc|cat\s*pos|pos\s*cat|puestocat|llloccat|lloccat|pcateg"),
    ("dorsal", r"dorsal|dor|dors|bib|dorsals|d"),
    ("nombre", r"nombres?|nom|apellidos?|cognoms?|corredor|corredora|atleta|participante|nombreyapellidos|apellidosynombre|nomicognoms"),
    ("club", r"club|equipo|equip|eq|entidad|team|clubequipo"),
    ("categoria", r"categoria|cat|categ|categorias"),
    ("sexo", r"sexo|sex|genero|s|m/f|mf"),
    ("tiempo", r"tiempo|meta|oficial|toficial|temps|tiempooficial|marca|time|final|tfinal|tiempofinal|tpo|t"),
    ("neto", r"neto|real|treal|tiemporeal|chip|tchip|tneto|tiemponeto|tempsreal"),
]
_TILDES = str.maketrans("áéíóúàèòïüç", "aeiouaeoiuc")
_HORA = re.compile(r"^(?:\d{1,2}:)?\d{1,2}:\d{2}(?:[.,:]\d{1,3})?$")
# Tramos de niños: no se publican (son menores y además no es la carrera de los adultos).
_MENORES = re.compile(r"\b(?:sub[\s-]?\d{1,2}|chupete|biber[oó]n|pre-?benjam[ií]n|benjam[ií]n|alev[ií]n|infantil|cadete|juvenil|escolar|menores|peques|txiki|beb[eé]s|pitufo)", re.I)
_SEXO = re.compile(r"\b(masc(?:ulin[oa]s?|ul[ií]|\.)?|fem(?:enin[oa]s?|en[ií]|\.)?|hombres?|mujeres?)(?!\w)", re.I)


def _clave(texto: str) -> str:
    return re.sub(r"[\s.:\-_()/]", "", texto.casefold().translate(_TILDES))


def campo_de(texto: str) -> Optional[str]:
    k = _clave(texto)
    for campo, patron in _CAMPOS:
        if re.fullmatch(patron, k):
            return campo
    return None


def _lineas(palabras: list[dict]) -> list[list[dict]]:
    """Agrupa las palabras de una página en renglones (misma altura, con un poco de margen)."""
    salida: list[list[dict]] = []
    for p in sorted(palabras, key=lambda w: (round(w["top"]), w["x0"])):
        if salida and abs(salida[-1][0]["top"] - p["top"]) <= 2.5:
            salida[-1].append(p)
        else:
            salida.append([p])
    return [sorted(l, key=lambda w: w["x0"]) for l in salida]


def cabecera(linea: list[dict]) -> Optional[list[tuple[Optional[str], float, float]]]:
    """Si el renglón es una cabecera de clasificación, sus columnas: (campo, x0, x1). Junta «T. Oficial», «P. Cat»."""
    columnas: list[tuple[Optional[str], float, float]] = []
    i = 0
    while i < len(linea):
        w = linea[i]
        if i + 1 < len(linea) and linea[i + 1]["x0"] - w["x1"] < 6:
            a, b, junto = campo_de(w["text"]), campo_de(linea[i + 1]["text"]), campo_de(w["text"] + linea[i + 1]["text"])
            if junto and (a is None or b is None or junto not in (a, b)):
                columnas.append((junto, w["x0"], linea[i + 1]["x1"]))
                i += 2
                continue
        columnas.append((campo_de(w["text"]), w["x0"], w["x1"]))
        i += 1
    campos = [c for c, _, _ in columnas]
    tiene_puesto = "puesto" in campos or "puesto_general" in campos
    if tiene_puesto and "nombre" in campos and ("tiempo" in campos or "neto" in campos) and sum(c is not None for c in campos) >= 3:
        return columnas
    return None


def _columna(w: dict, columnas: list[tuple[Optional[str], float, float]]) -> int:
    """Debajo de qué cabecera cae la palabra: la que más la solapa; si ninguna, la última que empieza a su izquierda
    (los textos largos, como el club, se salen del ancho de su cabecera hacia la derecha)."""
    mejor, solape = -1, 0.0
    for i, (_, x0, x1) in enumerate(columnas):
        s = min(w["x1"], x1) - max(w["x0"], x0)
        if s > solape:
            mejor, solape = i, s
    if mejor >= 0:
        return mejor
    izquierda = [i for i, (_, x0, _) in enumerate(columnas) if x0 <= w["x0"] + 1]
    return izquierda[-1] if izquierda else 0


def repartidor(filas: list[list[dict]], columnas):
    """Columna de cada palabra a partir de los huecos verticales de las filas: donde (casi) ninguna fila tiene texto hay
    una separación. Así da igual que la columna vaya alineada a la izquierda o a la derecha de su cabecera, y un nombre
    larguísimo que invade la columna de al lado no borra la separación. Si en un trozo caben dos cabeceras distintas
    (columnas pegadas), se decide palabra a palabra por la cabecera de encima."""
    ocupado: dict[int, int] = {}
    for f in filas:
        for x in {x for w in f for x in range(int(w["x0"]), int(w["x1"]) + 1)}:
            ocupado[x] = ocupado.get(x, 0) + 1
    umbral = len(filas) // 30  # hasta un 3 % de filas pueden pisar un hueco
    tramos: list[list[float]] = []
    for x in sorted(k for k, v in ocupado.items() if v > umbral):
        if tramos and x - tramos[-1][1] <= 3:
            tramos[-1][1] = x
        else:
            tramos.append([x, x])
    centros = [((a + b) / 2, i) for i, (_, a, b) in enumerate(columnas)]
    destino: list[Optional[int]] = []
    for x0, x1 in tramos:
        dentro = [i for c, i in centros if x0 - 2 <= c <= x1 + 2]
        if len({columnas[i][0] for i in dentro}) == 1:
            destino.append(dentro[0])
        elif not dentro:
            destino.append(min(centros, key=lambda t: min(abs(t[0] - x0), abs(t[0] - x1)))[1])
        else:
            destino.append(None)

    def tramo(w: dict) -> Optional[int]:
        centro = (w["x0"] + w["x1"]) / 2
        return next((k for k, (x0, x1) in enumerate(tramos) if x0 - 0.5 <= centro <= x1 + 0.5), None)

    # Trozos con dos cabeceras (p. ej. «Atleta» a la izquierda y «Club» alineado a la derecha): en cada fila, sus
    # palabras se parten por el hueco más grande; lo de la izquierda es de la primera cabecera y lo otro de la segunda.
    elegidas: dict[int, int] = {}
    for k, (x0, x1) in enumerate(tramos):
        dentro = sorted({columnas[i][0]: i for c, i in centros if x0 - 2 <= c <= x1 + 2}.values(), key=lambda i: columnas[i][1])
        if destino[k] is not None or len(dentro) != 2 or not all(columnas[i][0] in ("nombre", "club", "categoria") for i in dentro):
            continue
        izquierda, derecha = dentro
        for f in filas:
            ws = sorted((w for w in f if tramo(w) == k), key=lambda w: w["x0"])
            if not ws:
                continue
            huecos = [(b["x0"] - a["x1"], n) for n, (a, b) in enumerate(zip(ws, ws[1:]), 1)]
            hueco, corte = max(huecos, default=(0, 0))
            if hueco < 8:  # una sola pieza: según a qué lado de su trozo se pegue
                corte = len(ws) if ws[0]["x0"] - x0 <= x1 - ws[-1]["x1"] else 0
            for n, w in enumerate(ws):
                elegidas[id(w)] = izquierda if n < corte else derecha

    def columna(w: dict) -> int:
        if id(w) in elegidas:
            return elegidas[id(w)]
        k = tramo(w)
        return _columna(w, columnas) if k is None or destino[k] is None else destino[k]
    return columna


def _ancla(linea: list[dict], columnas) -> bool:
    """Renglón con puesto y tiempo: el de un corredor (su nombre o su club pueden ir partidos en renglones de al lado)."""
    puestos = [w["text"] for w in linea if columnas[_columna(w, columnas)][0] in ("puesto", "puesto_general")]
    return bool(puestos) and bool(re.fullmatch(r"\d{1,5}\.?", puestos[0])) and any(_HORA.match(w["text"]) for w in linea)


def _fila(linea: list[dict], columnas, columna=None) -> Optional[Corredor]:
    celdas: dict[str, list[str]] = {}
    for w in sorted(linea, key=lambda w: (round(w["top"]), w["x0"])):
        campo = columnas[(columna or (lambda w: _columna(w, columnas)))(w)][0]
        if campo:
            celdas.setdefault(campo, []).append(w["text"])
    texto = {k: " ".join(v) for k, v in celdas.items()}
    puestos = celdas.get("puesto_general") or celdas.get("puesto") or []
    # Si en la casilla del puesto hay dos números (el general y el de su sexo, pegados), manda el primero.
    puesto = puestos[0] if puestos else ""
    if not re.fullmatch(r"\d{1,5}\.?", puesto):
        return None
    tiempo = next((segundos(t) for t in celdas.get("tiempo", []) if _HORA.match(t)), None)
    neto = next((segundos(t) for t in celdas.get("neto", []) if _HORA.match(t)), None)
    if not tiempo:
        tiempo, neto = neto, None
    # Números junto al nombre (algunos ponen ahí el puesto entre las mujeres, o se cuelan erratas): fuera.
    nombre = re.sub(r"\d+", " ", texto.get("nombre") or "")
    if nombre.count(",") == 1:  # «Apellidos, Nombre»
        apellidos, nombre = nombre.split(",")
        nombre = f"{nombre} {apellidos}"
    nombre = nombre_propio(nombre)
    if not tiempo or not nombre or not re.search(r"[^\W\d_]{2}", nombre):
        return None
    categoria = texto.get("categoria") or ""
    sexo_txt = texto.get("sexo") or ""
    m = _SEXO.search(categoria) or _SEXO.search(sexo_txt)
    sexo = ("F" if m[1].lower().startswith(("f", "muj")) else "M") if m else {"m": "M", "h": "M", "f": "F", "d": "F"}.get(_clave(sexo_txt))
    # Lo que se cuela de las columnas de al lado: números sueltos, tiempos, «NA».
    categoria = limpio(re.sub(r"(?<!\S)(?:[\d:.,]+|NA|N/A|·|-)(?!\S)", " ", _SEXO.sub("", categoria)))
    club = limpio(re.sub(r"(?:(?<!\S)(?:[\d:.,]+|NA|N/A|·|-)|(?<=[A-ZÁÉÍÓÚÑ])\d+)$", "", (texto.get("club") or "").strip()))
    pc = texto.get("puesto_categoria", "").strip().rstrip(".")
    dorsal = (texto.get("dorsal") or "").strip()
    return Corredor(puesto=int(puesto.rstrip(".")), nombre=nombre, tiempo=tiempo, neto=neto,
                    dorsal=dorsal if dorsal.isdigit() else None, sexo=sexo, categoria=categoria,
                    puesto_categoria=int(pc) if pc.isdigit() else None, club=nombre_propio(club))


def valida(corredores: list[Corredor]) -> bool:
    """Puestos 1, 2, 3… seguidos y tiempos que suben. Algunos cronometradores ordenan por tiempo neto y enseñan el
    oficial, así que se aceptan bajadas pequeñas (de un minuto como mucho, en una de cada cuatro filas a lo sumo)."""
    if len(corredores) < 3:
        return False
    if [c.puesto for c in corredores] != list(range(1, len(corredores) + 1)):
        return False
    bajadas = [a.tiempo - b.tiempo for a, b in zip(corredores, corredores[1:]) if b.tiempo < a.tiempo]
    return all(x <= 60 for x in bajadas) and len(bajadas) <= max(2, len(corredores) // 4)


def leer_pdf(contenido: bytes) -> list[tuple[str, list[Corredor]]]:
    import pdfplumber

    with pdfplumber.open(io.BytesIO(contenido)) as pdf:
        return tramos([p.extract_words(keep_blank_chars=False, use_text_flow=False, x_tolerance=1.5) for p in pdf.pages])


def tramos(paginas: list[list[dict]]) -> list[tuple[str, list[Corredor]]]:
    """Tramos de clasificación de las páginas (palabras con x0, x1, top): (título, corredores). Un tramo nuevo empieza
    cuando el puesto vuelve a 1. Cada tramo se valida por separado; los que no cuadran se tiran."""
    brutos: list[tuple[str, list[Corredor]]] = []
    columnas = None
    titulo: list[str] = []
    for palabras in paginas:
        sueltas: list[str] = []
        bloque: list[list[dict]] = []  # renglones bajo la cabecera vigente, hasta la siguiente o el final de la página

        def cerrar() -> None:
            nonlocal sueltas
            anclas = [i for i, l in enumerate(bloque) if _ancla(l, columnas)]
            filas = {i: list(bloque[i]) for i in anclas}
            # Hasta dónde llega un corredor: menos de media separación entre corredores (y nunca más de 12 puntos).
            pasos = sorted(bloque[b][0]["top"] - bloque[a][0]["top"] for a, b in zip(anclas, anclas[1:]))
            alcance = min(12.0, 0.45 * pasos[len(pasos) // 2]) if pasos else 9.0
            for i, l in enumerate(bloque):
                if i in filas:
                    continue
                cerca = min(anclas, key=lambda j: abs(bloque[j][0]["top"] - l[0]["top"]), default=None)
                if cerca is not None and abs(bloque[cerca][0]["top"] - l[0]["top"]) <= alcance:
                    filas[cerca] += l  # trozo de nombre o de club partido en dos renglones
            columna = repartidor(list(filas.values()), columnas)
            for i in sorted(set(range(len(bloque))) | set(filas)):
                if i in filas:
                    c = _fila(filas[i], columnas, columna)
                    if c is None:
                        continue
                    if c.puesto == 1 or not brutos:
                        brutos.append((" · ".join(sueltas[-2:] or titulo[-2:]), []))
                    brutos[-1][1].append(c)
                    sueltas = []
                elif all(abs(bloque[j][0]["top"] - bloque[i][0]["top"]) > alcance for j in anclas):
                    texto = " ".join(w["text"] for w in bloque[i])
                    # Renglón suelto: título de un tramo nuevo (si no es un número de página o una fecha).
                    if len(texto) < 80 and not re.search(r"\d{2}[/:-]\d{2}|p[aá]g", texto, re.I):
                        sueltas.append(texto)
            bloque.clear()

        for linea in _lineas(palabras):
            nuevas = cabecera(linea)
            if nuevas:
                if columnas:
                    cerrar()
                columnas = nuevas
                titulo = sueltas or titulo
                sueltas = []
            elif columnas:
                bloque.append(linea)
            else:
                sueltas.append(" ".join(w["text"] for w in linea))
        if columnas:
            cerrar()
    salida: list[tuple[str, list[Corredor]]] = []
    vistos: set[str] = set()
    for t, cs in brutos:
        cs = sorted(cs, key=lambda c: c.puesto)
        if _MENORES.search(t) or re.search(r"\blocal(?:es)?\b|categor[ií]as|podi|premi|equipos", t, re.I) or not valida(cs):
            continue
        # Detrás de la general suele venir la misma gente por categorías o por sexo: eso no es otra carrera.
        claves = {c.nombre for c in cs}
        if len(claves & vistos) >= len(claves) * 0.8:
            continue
        vistos |= claves
        salida.append((t, cs))
    # Si el PDF dice cuál es la general, lo demás son desgloses (por categoría, por sexo).
    generales = [x for x in salida if re.search(r"general|absolut|scratch", x[0], re.I) and not re.search(r"categor", x[0], re.I)]
    return generales or salida


def modalidades_pdf(contenido: bytes, nombre: str = "") -> list[Modalidad]:
    """Las modalidades de un PDF. `nombre` es el texto del enlace («Clasificación 10K»), que suele decir la distancia."""
    partes = leer_pdf(contenido)
    salida = []
    for titulo, corredores in partes:
        etiqueta = limpio(re.sub(r"(?i)\bclasificaci[oó]n(?:\s+general)?\b|\bclassificaci[oó]\b|\.pdf$", "", nombre)) or ""
        if len(partes) > 1:
            etiqueta = " · ".join(x for x in (etiqueta, limpio(titulo) or "") if x)
        salida.append(Modalidad(etiqueta.strip(" .·-"), km_de(nombre, 0) or km_de(titulo, 0), corredores))
    return salida


def tabla_html(*paginas: str) -> list[Corredor]:
    """Tabla HTML de clasificación (en una o varias páginas): las columnas se reconocen por su cabecera (<th>), igual
    que en los PDF, y se valida igual."""
    salida = sorted((c for codigo in paginas for c in filas_html(codigo)), key=lambda c: c.puesto)
    return salida if valida(salida) else []


def filas_html(codigo: str) -> list[Corredor]:
    tabla = re.search(r"<table\b.*?</table>", codigo, re.S)
    if not tabla:
        return []
    campos = [campo_de(limpio(th) or "") for th in re.findall(r"<th\b[^>]*>(.*?)</th>", tabla[0], re.S)]
    salida = []
    for fila in re.findall(r"<tr\b[^>]*>(.*?)</tr>", tabla[0], re.S):
        celdas = [limpio(td) or "" for td in re.findall(r"<td\b[^>]*>(.*?)</td>", fila, re.S)]
        if len(celdas) != len(campos):
            continue
        # Se reutiliza el lector de renglones: cada celda es una «palabra» bajo su cabecera.
        columnas = [(c, i * 10.0, i * 10.0 + 9) for i, c in enumerate(campos)]
        palabras = [{"text": t, "x0": i * 10.0 + 1, "x1": i * 10.0 + 8, "top": 0} for i, celda in enumerate(celdas)
                    for t in ([celda] if campos[i] in ("nombre", "club", "categoria") else celda.split()[:1])]
        c = _fila(palabras, columnas)
        if c:
            salida.append(c)
    return salida
