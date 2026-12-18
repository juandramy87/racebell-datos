"""Dónde publica cada plataforma la clasificación oficial de una carrera. Solo se guarda el ENLACE: nunca tiempos ni
nombres. Comprobado en cada web el 18/12/2026."""
from __future__ import annotations

import re
from typing import Optional

DE_CARRERA = "carrera"  # la dirección es de esa carrera
LISTADO = "listado"  # la dirección es la lista de clasificaciones de la plataforma: hay que buscarla allí

# Plataformas que ponen la clasificación en la propia ficha de la carrera (quizá en un apartado).
_EN_LA_FICHA = {
    "dorsalchip": "#PanelResultados", "sportmaniacs": "#results", "gesconchip": "", "rockthesport": "", "cronofinisher": "#info_clasificaciones",
    "chiplevante": "#clasificaciones1", "fga": "", "faex": "", "fca": "", "xipgroc": "", "cruzandolameta": "",
}
_LISTADOS = {
    "tecnocrono": "https://tecnocrono.com/clasificaciones/", "alcanzatumeta": "https://alcanzatumeta.es/resultados",
    "deportime": "https://deportime.es/resultados/", "todofondo": "https://www.todofondo.net/resultados/finalizadas/",
    "youevent": "https://www.youevent.es/sport/Clasificaciones.asp", "crono4sports": "https://crono4sports.com/resultados",
    "globaltempo": "https://www.global-tempo.com/servicios.php#resultados",
    "fetacyl": "https://www.fetacyl.org/listado-resultados/",
    "cronorunner": "https://inscripciones.cronorunner.com/eventos-pasados",
}
# El mismo camino de la ficha, cambiado: (plataforma, qué se busca, por qué se cambia).
_CAMINOS = [
    ("elitechip", re.compile(r"^(https://www\.elitechip\.net/\w+/competiciones/[^/?#]+)/?$"), r"\1/clasificacion"),
    ("lineadesalida", re.compile(r"^(https://www\.lineadesalida\.net)/carreras/([^/?#]+)/?$"), r"\1/resultados/\2"),
    ("sesca", re.compile(r"^https://crono\.sesca\.es/carrera/\?idCarrera=(\d+).*$"),
     r"https://crono.sesca.es/carrera/carrera-clasificacion/?idCarrera=\1"),
    ("cronius", re.compile(r"^(https://inscripciones\.croniussport\.es/inscripcion/[^/?#]+)/?$"), r"\1/clasificaciones/"),
    ("runvasport", re.compile(r"^(https://(?:www\.avaibooksports\.com|inscripciones\.runvasport\.es)/inscripcion/[^/?#]+)/?$"),
     r"\1/clasificaciones/"),
]


def enlace(fuentes: list[tuple[str, str]]) -> Optional[dict]:
    """{"url": …, "tipo": …} con la mejor de sus fuentes (id, url); None si ninguna plataforma conocida la publica."""
    for ident, url in fuentes:
        for plataforma, patron, cambio in _CAMINOS:
            if ident == plataforma and patron.match(url):
                return {"url": patron.sub(cambio, url), "tipo": DE_CARRERA}
        if ident in _EN_LA_FICHA and re.match(r"^https?://[^/]+/.+", url):
            apartado = _EN_LA_FICHA[ident]
            return {"url": url.split("#")[0] + apartado if apartado else url, "tipo": DE_CARRERA}
    for ident, _ in fuentes:
        if ident in _LISTADOS:
            return {"url": _LISTADOS[ident], "tipo": LISTADO}
    return None
