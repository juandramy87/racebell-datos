"""Clasificaciones oficiales completas, en un formato único para la app. Un archivo por carrera, que se publica en
Cloudflare y NO se guarda en git: si alguien pide que se quite su resultado, tiene que poder desaparecer del todo."""
from __future__ import annotations

import html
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


def elitechip(items: list[dict]) -> list[Corredor]:
    salida = []
    for x in items:
        if x.get("retirado") or x.get("esEquipo") or not x.get("posicion"):
            continue
        oficial, _, neto = str(x.get("col11") or "").partition("/")
        nombre = nombre_propio(x.get("col3"))
        if not nombre:
            continue
        salida.append(Corredor(
            puesto=int(x["posicion"]), nombre=nombre, tiempo=segundos(oficial), neto=segundos(neto),
            dorsal=str(x["dorsal"]) if x.get("dorsal") else None, sexo={1: "M", 2: "F"}.get(x.get("genero")),
            categoria=limpio(x.get("categoria")), puesto_categoria=x.get("posicionCat") or None, club=nombre_propio(x.get("searchClub"))))
    return sorted(salida, key=lambda c: c.puesto)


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
