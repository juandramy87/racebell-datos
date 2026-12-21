"""Clasificaciones oficiales completas, en un formato único para la app. Un archivo por carrera, que se publica en
Cloudflare y NO se guarda en git: si alguien pide que se quite su resultado, tiene que poder desaparecer del todo."""
from __future__ import annotations

import html
import json
import re
from dataclasses import asdict, dataclass
from typing import Optional


@dataclass
class Corredor:
    puesto: int
    nombre: str
    tiempo: Optional[int]  # oficial, en segundos
    neto: Optional[int] = None
    dorsal: Optional[str] = None
    sexo: Optional[str] = None  # 'M' | 'F'
    categoria: Optional[str] = None
    puesto_categoria: Optional[int] = None
    club: Optional[str] = None


@dataclass
class Modalidad:
    nombre: str
    km: Optional[float]
    corredores: list[Corredor]


def a_dict(fuente: str, url: str, modalidades: list[Modalidad]) -> dict:
    """Filas como listas, en el orden de `campos`: con miles de corredores ocupa la mitad."""
    campos = ["puesto", "nombre", "tiempo", "neto", "dorsal", "sexo", "categoria", "puesto_categoria", "club"]
    return {"fuente": fuente, "url": url, "campos": campos, "modalidades": [
        {"nombre": m.nombre, "km": m.km, "corredores": [[asdict(c)[k] for k in campos] for c in m.corredores]}
        for m in modalidades if m.corredores]}


def segundos(texto: object) -> Optional[int]:
    """«00:29:16:080», «0:33:52», «23:30» → segundos (sin redondear hacia arriba)."""
    m = re.search(r"(?:(\d{1,2}):)?(\d{1,3}):(\d{2})(?!\d)", str(texto or ""))
    if not m or int(m[3]) > 59 or (m[1] and int(m[2]) > 59):
        return None
    return (int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3])) or None


def limpio(texto: object) -> Optional[str]:
    s = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(texto or "")))).strip()
    return s or None


def nombre_propio(texto: object) -> Optional[str]:
    """«GARCÍA LÓPEZ» → «García López»; lo que ya viene con minúsculas no se toca."""
    s = limpio(texto)
    if not s or s != s.upper():
        return s
    menores = {"de", "del", "la", "las", "los", "y", "i"}
    return " ".join(p if i and p in menores else "-".join(x[:1].upper() + x[1:] for x in p.split("-"))
                    for i, p in enumerate(s.lower().split()))


def _tiempos_elitechip(x: dict) -> Optional[tuple[int, Optional[int]]]:
    """La columna del tiempo cambia de una carrera a otra (al lado van parciales, ritmo y diferencia): es la única con la
    forma «oficial/neto». Con «##» delante, el corredor no terminó. Sin esa columna vale el total en milisegundos."""
    for clave, valor in x.items():
        m = re.fullmatch(r"(##)?([\d:]+)/([\d:]+)", str(valor)) if clave.startswith("col") else None
        if m:
            oficial = segundos(m[2])
            return None if m[1] or not oficial else (oficial, segundos(m[3]))
    if any(str(v).startswith("##") for k, v in x.items() if k.startswith("col")):
        return None
    total = int(x.get("totalTiempoTicks") or 0) // 1000
    # Sin neto ni total: de las casillas con un tiempo suelto (tiempo, ritmo y diferencia) el de carrera es el mayor.
    total = total or max((segundos(v) or 0 for k, v in x.items() if k.startswith("col") and re.fullmatch(r"[\d:]+:\d{2}", str(v))), default=0)
    return (total, None) if total else None


def km_de(nombre: str, medidos: float) -> Optional[float]:
    """La distancia del nombre («22K», «Mitja Marató») manda sobre la de los tramos, que a veces está mal puesta."""
    kms = {float(k.replace(",", ".")) for k in re.findall(r"(?<![\d.,])(\d{1,3}(?:[.,]\d{1,3})?)\s*k(?:m|ms)?\b", nombre, re.I)}
    if len(kms) == 1:
        return kms.pop() or None
    if re.search(r"\b(?:mitja|media|mig|1/2)\s+marat", nombre, re.I):
        return 21.0975
    return round(medidos, 3) or None


def elitechip(items: list[dict]) -> list[Corredor]:
    salida = []
    for x in items:
        tiempos = _tiempos_elitechip(x)
        nombre = nombre_propio(x.get("col3"))
        if x.get("retirado") or x.get("esEquipo") or not x.get("posicion") or not tiempos or not nombre:
            continue
        salida.append(Corredor(
            puesto=int(x["posicion"]), nombre=nombre, tiempo=tiempos[0], neto=tiempos[1],
            dorsal=str(x["dorsal"]) if x.get("dorsal") else None, sexo={1: "M", 2: "F"}.get(x.get("genero")),
            categoria=limpio(x.get("categoria")), puesto_categoria=x.get("posicionCat") or None, club=nombre_propio(x.get("col6") or x.get("searchClub"))))
    return sorted(salida, key=lambda c: c.puesto)


def recorridos_elitechip(pagina: str) -> list[dict]:
    """Las distancias de la competición, del estado de Next incluido en la página. Sin las que piden ocultar los
    nombres, las que no son a pie ni las que van por horas (ganan las vueltas, no el tiempo)."""
    estado = "".join(json.loads(f'"{x}"') for x in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', pagina, re.S))
    for m in re.finditer(r'"recorridos":(?=\{")', estado):
        datos = json.JSONDecoder().raw_decode(estado[m.end():])[0]
        # El mismo nombre lo usa un recuento de inscritos, que no trae la competición.
        if not any("idCompeticion" in r for r in datos.values()):
            continue
        return [{"id": int(k), "competicion": r["idCompeticion"], "nombre": limpio(r.get("detalle")) or "",
                 "km": km_de(limpio(r.get("detalle")) or "", max((t.get("distanciaAcumulada") or 0 for t in r.get("tramos") or []), default=0) / 1000)}
                for k, r in datos.items() if r.get("idCompeticion") and not r.get("ocultarNombres") and not r.get("soloEquipos")
                and not re.search(r"patina|roller|bici|btt|ciclis|\bhor(?:a|as|es)\b", r.get("detalle") or "", re.I)]
    return []


def sesca(pagina: str) -> list[Corredor]:
    """Tabla con: Pos., Pos. cat., nombre, apellidos, club, dorsal y tiempo. Las columnas se buscan por su contenido."""
    salida = []
    for fila in re.findall(r"<tr.*?</tr>", pagina, re.S):
        celdas = [limpio(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", fila, re.S)]
        con_tiempo = next((i for i, c in enumerate(celdas) if c and re.fullmatch(r"\d{1,2}:\d{2}:\d{2}(?:[:.,]\d+)?", c)), None)
        if con_tiempo is None or con_tiempo < 6 or not (celdas[0] or "").isdigit():
            continue
        nombre = " ".join(n for n in (nombre_propio(celdas[2]), nombre_propio(celdas[3])) if n)
        if not nombre:
            continue
        salida.append(Corredor(
            puesto=int(celdas[0]), nombre=nombre, tiempo=segundos(celdas[con_tiempo]), dorsal=celdas[con_tiempo - 1],
            puesto_categoria=int(celdas[1]) if (celdas[1] or "").isdigit() else None, club=nombre_propio(celdas[4])))
    return sorted(salida, key=lambda c: c.puesto)


def _tiempo_estricto(texto: object) -> Optional[int]:
    """Solo «HH:MM:SS» o «MM:SS» (con centésimas o no): basura como «5124095576030:05:55.21» no vale."""
    s = str(texto or "").strip()
    return segundos(s) if re.fullmatch(r"(?:\d{1,2}:)?\d{1,2}:\d{2}(?:[.,]\d+)?", s) else None


def _sexo(texto: object) -> Optional[str]:
    s = str(texto or "").strip().casefold()
    return {"1": "M", "m": "M", "masculino": "M", "hombre": "M", "2": "F", "f": "F", "femenino": "F", "mujer": "F"}.get(s)


def metas_dorsalchip(pagina: str) -> list[str]:
    """Rutas de los JSON de meta de la ficha de Dorsalchip (sin los filtrados por categoría ni los puntos intermedios)."""
    rutas = []
    for a in re.findall(r"<a\b[^>]*class='VerControlDePaso'[^>]*>", pagina):
        ruta = re.search(r"ruta='([^']+)'", a)
        if ruta and re.search(r"nombrepunto='META'", a) and ruta[1] not in rutas:
            rutas.append(ruta[1].replace("\\", "/"))
    return rutas


# Categorías infantiles: si una carrera de Dorsalchip mezcla todas las distancias en un solo listado sin decir la
# distancia, los niños (que corren mucho menos) se quitan para que el puesto de los adultos tenga sentido.
_MENORES = re.compile(r"\b(?:chupete|biber[oó]n|mini|pre-?benjam[ií]n|benjam[ií]n|alev[ií]n|infantil|sub-?(?:6|8|10|12|14))\b", re.I)


def dorsalchip(filas: list[dict]) -> list[Modalidad]:
    """JSON de meta de Dorsalchip. Todas las distancias van en una sola lista ordenada por tiempo; la distancia va al
    principio de «prueba» («10KM SENIOR Masculino»). Se separa por distancia y se numera el puesto dentro de cada una."""
    grupos: dict[str, list[tuple[int, dict]]] = {}
    for x in filas:
        prueba = limpio(x.get("prueba")) or ""
        m = re.match(r"(\d{1,3}(?:[.,]\d{1,3})?\s*K(?:M|MS)?)\b\s*(.*)", prueba, re.I)
        distancia, resto = (m[1].upper().replace(" ", ""), m[2]) if m else ("", prueba)
        if not distancia and _MENORES.search(resto):
            continue
        if not str(x.get("posicion") or "").isdigit() or str(x.get("penalizacion") or "").strip():
            continue
        grupos.setdefault(distancia, []).append((int(x["posicion"]), x))
    salida = []
    for distancia, lista in grupos.items():
        corredores = []
        for _, x in sorted(lista, key=lambda t: t[0]):
            tiempo, nombre = _tiempo_estricto(x.get("tiempo")), nombre_propio(x.get("nombre"))
            if not tiempo or not nombre:
                continue
            prueba = limpio(x.get("prueba")) or ""
            sexo = re.search(r"\b(masculino|femenino)\s*$", prueba, re.I)
            categoria = re.sub(r"^\d{1,3}(?:[.,]\d{1,3})?\s*K(?:M|MS)?\b\s*", "", prueba, flags=re.I)
            categoria = re.sub(r"\s*\b(?:masculino|femenino)\s*$", "", categoria, flags=re.I).strip() or None
            corredores.append(Corredor(
                puesto=len(corredores) + 1, nombre=nombre, tiempo=tiempo, dorsal=limpio(x.get("dorsal")),
                sexo=_sexo(sexo[1]) if sexo else None, categoria=categoria,
                puesto_categoria=int(x["posicionprueba"]) if str(x.get("posicionprueba") or "").isdigit() else None,
                club=nombre_propio(x.get("club"))))
        # Junto a distancias con nombre, lo que no lo trae suelen ser carreras de niños u otras pruebas.
        nombre = distancia or ("Otras categorías" if len(grupos) > 1 else "")
        salida.append(Modalidad(nombre, km_de(distancia, 0) if distancia else None, corredores))
    return sorted(salida, key=lambda m: -(m.km or 0))


def eventos_lineadesalida(pagina: str) -> list[tuple[int, str]]:
    """Las distancias de la carrera, del selector «Seleccionar evento» de la página de resultados."""
    bloque = re.search(r'<select[^>]*id="formSelectEvento".*?</select>', pagina, re.S)
    return [(int(i), limpio(n) or "") for i, n in re.findall(r'<option value="(\d+)"[^>]*>(.*?)</option>', bloque[0] if bloque else "", re.S)]


def lineadesalida(filas: list[dict]) -> list[Corredor]:
    """JSON de la tabla de resultados de Línea de Salida. Sin puesto (0) son retirados o descalificados."""
    salida = []
    for x in filas:
        nombre = " ".join(n for n in (nombre_propio(x.get("nombre")), nombre_propio(x.get("apellidos"))) if n)
        tiempo = _tiempo_estricto(x.get("tiempo_final"))
        if not x.get("posicion") or not nombre or not tiempo:
            continue
        salida.append(Corredor(
            puesto=int(x["posicion"]), nombre=nombre, tiempo=tiempo, neto=_tiempo_estricto(x.get("tiempo_real")),
            dorsal=str(x["dorsal"]) if x.get("dorsal") else None, sexo=_sexo(x.get("sexo")), categoria=limpio(x.get("categoria")),
            puesto_categoria=x.get("pos_categoria") or None, club=nombre_propio(x.get("club"))))
    return sorted(salida, key=lambda c: c.puesto)


def _tiempo_wiclax(texto: object) -> Optional[int]:
    """«00h08'23,1» o «01h02'03» → segundos; «Abandono», «Descalificado»… → None."""
    m = re.fullmatch(r"(\d{1,2})h(\d{2})'(\d{2})(?:[,.]\d+)?", str(texto or "").strip())
    return (int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])) or None if m else None


def _nombre_wiclax(texto: object) -> Optional[str]:
    """«APELLIDOS, NOMBRE» → «Nombre Apellidos»."""
    s = str(texto or "")
    if s.count(",") == 1:
        apellidos, nombre = s.split(",")
        s = f"{nombre} {apellidos}"
    return nombre_propio(s)


def wiclax(xml: bytes) -> list[Modalidad]:
    """Archivo .clax de Wiclax (el que carga su visor público G-Live): <E> son los inscritos (dorsal, nombre, club, sexo,
    categoría, recorrido) y <R> las llegadas (dorsal y tiempo). Se ordena por tiempo dentro de cada recorrido; los
    recorridos de niños no se publican."""
    import xml.etree.ElementTree as ET

    raiz = ET.fromstring(xml.decode("utf-8-sig", "replace").lstrip("\ufeff"))
    inscritos = {e.get("d"): e for e in raiz.iter("E") if e.get("d")}
    km = {p.get("nom") or "": (float(p.get("distance") or 0) / 1000) for p in raiz.iter("Pcs")}
    llegadas: dict[str, list[tuple[int, ET.Element]]] = {}
    for r in raiz.iter("R"):
        e, tiempo = inscritos.get(r.get("d")), _tiempo_wiclax(r.get("t"))
        if e is None or not tiempo or not nombre_propio(e.get("n")):
            continue
        llegadas.setdefault(e.get("p") or "", []).append((tiempo, e))
    adultos = {r: l for r, l in llegadas.items()
               if not re.search(r"\b(?:sub[\s-]?\d{1,2}|chupete|biber[oó]n|benjam|alev[ií]n|infantil|cadete|juvenil|escolar|menores|peques)", r, re.I)}
    salida = []
    for recorrido, lista in adultos.items():
        corredores = [Corredor(puesto=i, nombre=_nombre_wiclax(e.get("n")), tiempo=t, dorsal=e.get("d"), sexo=_sexo(e.get("x")),
                               categoria=limpio(e.get("ca")), club=nombre_propio(e.get("c")))
                      for i, (t, e) in enumerate(sorted(lista, key=lambda x: x[0]), 1)]
        salida.append(Modalidad(recorrido if len(adultos) > 1 else "", km_de(recorrido, km.get(recorrido, 0)), corredores))
    return sorted(salida, key=lambda m: -(m.km or 0))
