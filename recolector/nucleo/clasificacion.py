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
