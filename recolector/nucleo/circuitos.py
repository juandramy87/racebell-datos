"""Circuitos (provinciales, copas, ligas): qué pruebas tienen, cuáles quedan y cuándo será, más o menos, la próxima
edición de las que ya se han corrido.

Las pruebas las lee Claude en el calendario OFICIAL de cada circuito y las apunta en `circuitos.json`. Con ellas:
- cada prueba se busca entre las carreras ya recogidas (mismo pueblo o nombre parecido, fecha cercana): manda la plataforma;
- si nadie la tiene y su fecha oficial no ha pasado, se añade al calendario;
- si ya se corrió, se añade la próxima edición con `fecha_estimada` (mismo día de la semana, un año después), bien
  señalada y sin estado de inscripción, hasta que alguna fuente dé la fecha de verdad."""
from __future__ import annotations

from datetime import date, timedelta

from nucleo import normalizar as nz
from nucleo.duplicados import _palabras
from nucleo.modelo import Carrera, Fuente

ID = "circuitos"
MARGEN_FIRME = 10  # días: una plataforma puede haber movido un poco la fecha oficial
MARGEN_ESTIMADA = 45
# Además de las palabras vacías de duplicados: tampoco dicen qué carrera es.
_COMUNES = {"ciudad", "villa", "running", "run", "series", "milla", "legua", "noche", "montana", "vertical", "medio", "pedestre"}
_MONTE = {"montaña", "trail"}
AVISO_ESTIMADA = "Fecha estimada a partir de la edición anterior: aún no hay fecha oficial"


def _propias(nombre: str) -> set[str]:
    return _palabras(nombre) - _COMUNES


def proxima_edicion(fecha: date) -> date:
    """Mismo día de la semana un año después. Nochevieja (y Reyes) no se mueven."""
    if (fecha.month, fecha.day) in {(12, 31), (1, 5), (1, 6)}:
        return fecha.replace(year=fecha.year + 1)
    return fecha + timedelta(days=364)


def es_la_prueba(p: dict, fecha: date, c: Carrera, margen: int) -> bool:
    dias = abs((c.fecha - fecha).days)
    if dias > margen:
        return False
    monte = p.get("modalidad") in _MONTE
    if c.modalidad and (c.modalidad in _MONTE) != monte:
        return False
    provincia = nz.provincia(p.get("provincia"))
    if c.provincia and provincia and c.provincia != provincia:
        return False
    pueblo, otro = nz.clave(p.get("poblacion")), nz.clave(c.poblacion)
    del_pueblo = set(pueblo.split()) | set(otro.split())
    a, b = _propias(p["nombre"]) - del_pueblo, _propias(c.nombre) - del_pueblo
    if pueblo and pueblo == otro:
        # Pueblo pequeño y mismo día: es ella. Otro día (o una ciudad con varias): hace falta una palabra en común,
        # o que ninguna de las dos tenga nombre propio («Carrera Popular de Enix»).
        capital = pueblo == nz.clave(provincia)
        return bool(a & b) or (not capital and (dias == 0 or not a or not b))
    # La plataforma no da el pueblo, pero lo dice el nombre («Corbones Trail la Puebla de Cazalla»).
    if dias == 0 and pueblo and not otro and pueblo in nz.clave(c.nombre):
        return True
    a, b = _propias(p["nombre"]), _propias(c.nombre)
    return bool(a and b) and len(a & b) / len(a | b) >= 0.5


def _mas_cercana(p: dict, fecha: date, carreras: list[Carrera], margen: int) -> Carrera | None:
    # Con otra estimada solo si es el mismo día (la misma prueba en dos circuitos), no una vecina.
    hay = [c for c in carreras if es_la_prueba(p, fecha, c, 0 if c.fecha_estimada else margen)]
    return min(hay, key=lambda c: abs((c.fecha - fecha).days)) if hay else None


def _nueva(p: dict, fecha: date, circuito: dict, estimada: bool) -> Carrera:
    nombre = p["nombre"]
    if estimada:
        nombre = nz.sin_edicion(nombre)
    c = Carrera(nombre=nombre, fecha=fecha, fuente=Fuente(ID, circuito["url"]), poblacion=p.get("poblacion"),
                provincia=nz.provincia(p.get("provincia")), modalidad=p.get("modalidad") or nz.clasificar(p["nombre"])[1],
                distancias_km=[float(x) for x in p.get("distancias_km") or []])
    if estimada:
        c.fecha_estimada = True
        c.marcar(AVISO_ESTIMADA)
    elif circuito["id"].startswith("_"):
        c.previos.append(f"En el calendario oficial de {circuito['organiza']}")
    else:
        c.previos.append(f"Prueba de: {circuito['nombre']}")
    return c


def aplicar(carreras: list[Carrera], datos: dict, desde: date, hasta: date) -> tuple[list[Carrera], list[dict]]:
    """Devuelve las carreras que faltaban y los circuitos con sus pruebas. Cada prueba lleva `_carrera` (la de esa
    edición) y `_proxima` (la siguiente edición), que `publicar` cambia por sus id. Marca `prueba` en las carreras."""
    todas, nuevas, salida = list(carreras), [], []
    for circuito in datos.get("circuitos", []):
        pruebas = []
        for p in circuito["pruebas"]:
            oficial = date.fromisoformat(p["fecha"])
            pasada = oficial < desde
            fecha = proxima_edicion(oficial) if pasada else oficial
            c = _mas_cercana(p, fecha, todas, MARGEN_ESTIMADA if pasada else MARGEN_FIRME)
            if c is None and desde <= fecha <= hasta:
                c = _nueva(p, fecha, circuito, estimada=pasada)
                nuevas.append(c)
                todas.append(c)
            if c is not None and not c.prueba:
                c.prueba = f"{circuito['id']}:{nz.clave(p.get('poblacion') or p['nombre']).replace(' ', '-')}"
            pruebas.append({"nombre": p["nombre"], "fecha": p["fecha"], "poblacion": p.get("poblacion"),
                            "_carrera": None if pasada else c, "_proxima": c if pasada else None})
        if not circuito["id"].startswith("_"):
            salida.append({**{k: circuito.get(k) for k in ("id", "nombre", "organiza", "provincia", "url", "temporada")},
                           "pruebas": sorted(pruebas, key=lambda x: x["fecha"])})
    return nuevas, salida


def publicar(circuitos: list[dict], id_de: dict[int, str]) -> list[dict]:
    """Cambia las carreras por su id de carreras.json (`id_de`: id() del objeto → id)."""
    for circuito in circuitos:
        for p in circuito["pruebas"]:
            p["id"] = id_de.get(id(p.pop("_carrera")))
            p["proxima"] = id_de.get(id(p.pop("_proxima")))
    return circuitos
