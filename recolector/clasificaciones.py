"""Recoge las clasificaciones oficiales públicas de las carreras ya corridas (datos/carreras.json → «pasadas»).

Escribe un archivo por carrera y un índice en datos/clasificaciones/, que NO está en git: se publica en Cloudflare Pages
y de ahí lo descarga la app. Las de hace más de DIAS_REPASO días no se vuelven a pedir a su web: se copian de lo ya
publicado. Cada web se lee solo si su robots.txt lo permite.

    python clasificaciones.py [--max N] [--sin-publicado]

CLASIFICACIONES_RETIRADOS (secreto): quien pide no salir, como JSON [["id de la carrera", "Nombre Apellidos"], …].
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, quote, urljoin, urlparse

from nucleo.clasificacion import (Modalidad, a_dict, dorsalchip, elitechip, eventos_lineadesalida, km_de, limpio, lineadesalida,
                                  metas_dorsalchip, recorridos_elitechip, sesca, wiclax)
from nucleo.clasificacion_pdf import modalidades_pdf, tabla_html
from nucleo.red import USER_AGENT, descargar

DATOS = Path(__file__).with_name("datos")
SALIDA = DATOS / "clasificaciones"
PUBLICADO = "https://racebell-datos.pages.dev/clasificaciones/"
DIAS_REPASO = 7
POR_PAGINA = 500
MAX_PAGINAS = 60


def pagina(url: str) -> str:
    return descargar(url).decode("utf-8", "replace")


def leer_elitechip(url: str) -> list[Modalidad]:
    salida = []
    for r in recorridos_elitechip(pagina(url)):
        items: list[dict] = []
        for n in range(1, MAX_PAGINAS + 1):
            trozo = json.loads(pagina(f"https://www.elitechip.net/api/competitions/{r['competicion']}/results?idRoute={r['id']}"
                                      f"&page={n}&itemsPage={POR_PAGINA}&source=classification&query=&type=0")).get("items") or []
            items += trozo
            if len(trozo) < POR_PAGINA:
                break
        salida.append(Modalidad(r["nombre"], r["km"], elitechip(items)))
    return salida


def leer_sesca(url: str) -> list[Modalidad]:
    carrera = int(parse_qs(urlparse(url).query)["idCarrera"][0])
    indice = pagina(url)
    eventos = sorted({int(e) for e in re.findall(rf"clasificacion-listado/\?idCarrera={carrera}&(?:amp;|#0?38;)?evento=(\d+)", indice)})
    salida = []
    for e in eventos:
        lista = pagina(f"https://crono.sesca.es/carrera-clasificacion-listado/?idCarrera={carrera}&evento={e}")
        titulos = [limpio(h) for h in re.findall(r"<h[1-5][^>]*>(.*?)</h[1-5]>", lista, re.S)]
        nombre = next((h for h in reversed(titulos) if h and h != "Clasificación"), "") if len(eventos) > 1 else ""
        salida.append(Modalidad(nombre, None, sesca(lista)))
    return salida


def leer_dorsalchip(url: str) -> list[Modalidad]:
    """La ficha enlaza a un JSON público con la llegada a meta (el mismo que pinta su tabla)."""
    ficha = quote(url.split("#")[0], safe=":/%")
    salida: list[Modalidad] = []
    for ruta in metas_dorsalchip(pagina(ficha)):
        salida += dorsalchip(json.loads(pagina("https://www.dorsalchip.es/" + quote(ruta))).get("data") or [])
    # A veces dos fichas («5K y 10K» y «Media Maratón») comparten el mismo listado: cada una se queda con las suyas.
    nombre = urlparse(url).path.rsplit("/", 1)[-1].replace("_", " ")
    kms = {float(k.replace(",", ".")) for k in re.findall(r"(?<![\d.,])(\d{1,3}(?:[.,]\d{1,3})?)\s*k(?:m|ms)?\b", nombre, re.I)}
    if re.search(r"\b(?:media|mitja)\s+marat", nombre, re.I):
        kms.add(21.0)
    propias = [m for m in salida if m.km in kms]
    return propias or salida


def leer_lineadesalida(url: str) -> list[Modalidad]:
    """Una tabla por distancia («evento»); los datos son el JSON que pide la propia tabla de la página."""
    eventos = eventos_lineadesalida(pagina(url.split("#")[0]))
    salida = []
    for id_evento, nombre in eventos:
        filas = json.loads(pagina(f"https://www.lineadesalida.net/resultados/{id_evento}/dameresultados/"
                                  "?tipo_equipo=0&draw=1&start=0&length=10000")).get("data") or []
        salida.append(Modalidad(nombre if len(eventos) > 1 else "", km_de(nombre, 0), lineadesalida(filas)))
    return salida


# --- Clasificaciones en PDF -------------------------------------------------------------------------------------------
# Enlaces que no son la clasificación general de la carrera: reglamentos, inscritos, categorías, podios, niños,
# circuitos (la suma de varias carreras)…
_NO_ES_GENERAL = re.compile(r"inscrit|reglament|categor|podi|premi|trofeo|local|menores|ni[nñ]os|sub[-_ ]?\d|escolar|juvenil|"
                            r"young|relevo|diversidad|dorsal|horari|recorrido|cartel|circuito|tras[-_ ]|\bliga|lliga|/reg-|equipos|clubes|"
                            r"cate\b|clasificacion-por|apellidos|beb[eé]s|pitufo|\bminis?\b|senderis|marcha|caminata|andarines|nordic|n[oó]rdica|\bs\d{1,2}[-_]|chupete|benjam|alevin|infantil|cadete|horas", re.I)
_robots: dict[str, urllib.robotparser.RobotFileParser] = {}


def permitido(url: str) -> bool:
    """Lo que dice el robots.txt de esa web para esa dirección exacta (sin robots.txt, todo permitido; si prohíbe el
    paso con 401/403, nada)."""
    web = urlparse(url).netloc
    if web not in _robots:
        robots = urllib.robotparser.RobotFileParser()
        try:
            peticion = urllib.request.Request(f"https://{web}/robots.txt", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(peticion, timeout=30) as r:
                robots.parse(r.read().decode("utf-8", "replace").splitlines())
        except urllib.error.HTTPError as error:
            robots.parse(["User-agent: *", "Disallow: /" if error.code in (401, 403) else "Disallow:"])
        _robots[web] = robots
    return _robots[web].can_fetch(USER_AGENT, url)


def enlaces(codigo: str, base: str, patron: str) -> list[tuple[str, str]]:
    """(dirección absoluta, texto) de los enlaces cuyo href casa con `patron`, sin repetir y en orden."""
    salida: dict[str, str] = {}
    for href, texto in re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', codigo, re.S):
        href = html.unescape(href)
        if re.search(patron, href):
            url = urljoin(base, href)
            salida[url] = salida.get(url) or limpio(texto) or ""
    return list(salida.items())


def juntar(modalidades: list[Modalidad]) -> list[Modalidad]:
    """Varios PDF de la misma carrera: fuera los que repiten la misma gente (la general por sexos, por ejemplo)."""
    salida, vistos = [], set()
    for m in sorted(modalidades, key=lambda m: -len(m.corredores)):
        nombres = {c.nombre for c in m.corredores}
        if len(nombres & vistos) >= len(nombres) * 0.8:
            continue
        vistos |= nombres
        salida.append(m)
    # Junto a una carrera de verdad, las de menos de 2,5 km son las de los niños.
    if any((m.km or 0) >= 5 for m in salida):
        salida = [m for m in salida if not m.km or m.km >= 2.5]
    return salida


def leer_pdfs(pdfs: list[tuple[str, str]]) -> list[Modalidad]:
    salida: list[Modalidad] = []
    for url, texto in pdfs:
        etiqueta = (texto if texto and not texto.lower().endswith(".pdf") else "").replace("_", " ")
        if _NO_ES_GENERAL.search(f"{url} {texto}") or not permitido(url):
            continue
        contenido = descargar(url)
        if not contenido.startswith(b"%PDF"):
            continue
        salida += modalidades_pdf(contenido, etiqueta)
    salida = juntar(salida)
    if len(salida) == 1:
        salida[0].nombre = ""
    return salida


def leer_cronofinisher(url: str) -> list[Modalidad]:
    """Ficha del evento con los PDF de su «biblioteca» (clasificaciones, reglamento, inscritos…)."""
    base = url.split("#")[0]
    return leer_pdfs(enlaces(pagina(base), base, r"/images/biblioteca_eventos/\d+/[^/]+\.pdf$"))


def leer_atletismo_ext(url: str) -> list[Modalidad]:
    """Federación Extremeña: la actividad enlaza a «/descargar-actividad-N/resultados» (un PDF)."""
    return leer_pdfs(enlaces(pagina(url), url, r"/descargar-actividad-\d+/resultados$"))


def leer_fcatletisme(url: str) -> list[Modalidad]:
    """Federació Catalana: solo sus propios PDF de resultados del evento (los de otras webs no se leen)."""
    return leer_pdfs(enlaces(pagina(url), url, r"^https://fcatletisme\.cat/wp-content/uploads/\d{4}/\d{2}/resultat[^/]*\.pdf$"))


def leer_inscripciones(url: str) -> list[Modalidad]:
    """Avaibook Sports, Cronius y Runvasport (la misma plataforma): «Consulta en PDF» en la página de clasificaciones.
    La página puede estar servida desde otra de sus webs, que se saca de sus propios enlaces."""
    slug = re.search(r"/inscripcion/([^/]+)/", url)[1]
    if not permitido(url):
        return []
    codigo = pagina(url)
    web = re.search(rf'https://([a-z0-9.-]+)/inscripcion/{re.escape(slug)}/clasificaciones/', codigo)
    base = f"https://{web[1] if web else urlparse(url).netloc}/inscripcion/{slug}/clasificaciones/"
    bloque = re.search(r'id="clasificaciones-pdf".*?</fieldset>', codigo, re.S)
    return leer_pdfs(enlaces(bloque[0] if bloque else "", base, rf"/inscripcion/{re.escape(slug)}/resultados/[^/?#]+$"))


# --- Webs con un listado general de resultados ---------------------------------------------------------------------
_listados: dict[str, list[dict]] = {}
_VACIAS = {"carrera", "popular", "cursa", "trail", "marcha", "edicion", "edició", "memorial", "solidaria", "solidario",
           "cross", "media", "maraton", "maratón", "2026", "2027", "de", "del", "la", "el", "los", "las", "y", "i", "en"}


def _palabras(texto: str) -> set[str]:
    texto = texto.casefold().translate(str.maketrans("áéíóúàèòïüñç", "aeiouaeoiunc"))
    return {w for w in re.findall(r"[a-z0-9]+", texto) if len(w) > 2 and w not in _VACIAS and not re.fullmatch(r"[ivxlc]+", w)}


def emparejar(pasada: dict, entradas: list[dict]) -> dict | None:
    """La entrada del listado de la misma fecha cuyo nombre y lugar más se parecen a los de la pasada (y bastante)."""
    propias = _palabras(f"{pasada['nombre']} {pasada.get('poblacion') or ''}")
    del_nombre = _palabras(pasada["nombre"]) - _palabras(pasada.get("poblacion") or "")
    mejor, nota = None, 0.0
    for e in entradas:
        if e["fecha"] != pasada["fecha"] or not propias:
            continue
        suyas = _palabras(f"{e['titulo']} {e.get('lugar') or ''}")
        if del_nombre and not del_nombre & suyas:
            continue  # que no baste con el pueblo: el mismo día puede haber dos carreras allí
        n = len(propias & suyas) / min(len(propias), len(suyas) or 1)
        if n > nota:
            mejor, nota = e, n
    return mejor if nota >= 0.5 else None


def listado_alcanzatumeta() -> list[dict]:
    """Cada evento del listado: fecha, título, lugar y los PDF «Clasificación …» (el JSON de resultados lo prohíbe su
    robots.txt; los PDF de /uploads/resultados/ no)."""
    salida = []
    for art in re.findall(r'<article class="atmc-result".*?</article>', pagina("https://alcanzatumeta.es/resultados"), re.S):
        fecha = re.search(r'<time[^>]*datetime="(\d{4}-\d{2}-\d{2})"', art)
        titulo = re.search(r"<h3>(.*?)</h3>", art, re.S)
        lugar = re.search(r'<p class="atmc-where">(.*?)</p>', art, re.S)
        if fecha and titulo:
            salida.append({"fecha": fecha[1], "titulo": limpio(titulo[1]) or "", "lugar": limpio(lugar[1]) if lugar else "",
                           "pdfs": enlaces(art, "https://alcanzatumeta.es/resultados", r"/uploads/resultados/[^/]+\.pdf$")})
    return salida


def emparejar_alcanzatumeta(pasada: dict) -> tuple[str, list[Modalidad]] | None:
    if "alcanzatumeta" not in _listados:
        _listados["alcanzatumeta"] = listado_alcanzatumeta()
    e = emparejar(pasada, _listados["alcanzatumeta"])
    if not e or not e["pdfs"]:
        return None
    return e["pdfs"][0][0], leer_pdfs(e["pdfs"])


def listado_global_tempo() -> list[dict]:
    """La pestaña «Resultados, Galerías y Diplomas» de la portada: id, fecha y título de las últimas carreras."""
    portada = descargar("https://www.global-tempo.com/index.php").decode("latin-1")  # la web va en Latin-1
    bloque = portada[portada.find("id='contenido_tab_2'"):]
    return [{"id": i, "titulo": limpio(t) or "", "fecha": f"{a}-{m}-{d}"}
            for i, t, d, m, a in re.findall(r"carreras\.php\?id=(\d+)'><div class='cuadro_inscripcion'><h1>(.*?)</h1>.*?<h2>(\d\d)-(\d\d)-(\d{4})",
                                            bloque, re.S)]


def emparejar_global_tempo(pasada: dict) -> tuple[str, list[Modalidad]] | None:
    """La ficha de la carrera enlaza a su visor G-Live, que carga un archivo .clax (Wiclax) estático y público."""
    if "global-tempo" not in _listados:
        _listados["global-tempo"] = listado_global_tempo()
    e = emparejar(pasada, _listados["global-tempo"])
    if not e:
        return None
    ficha = f"https://www.global-tempo.com/carreras.php?id={e['id']}"
    clax = re.search(r"g-live\.html\?f=\.\./([^\"'&]+\.clax)", pagina(ficha), re.I)
    url = f"https://www.global-tempo.com/resultados/{clax[1]}" if clax else ""
    if not url or not permitido(url):
        return None
    return ficha, wiclax(descargar(url))


def listado_crono4sports() -> list[dict]:
    salida = []
    for slug, tarjeta in re.findall(r'<a href="https://crono4sports\.com/resultados/evento/([^"]+)"(.*?)</a>', pagina("https://crono4sports.com/resultados"), re.S):
        titulo = re.search(r'<div class="[^"]*group-hover[^"]*">(.*?)</div>', tarjeta, re.S)
        fecha = re.search(r"(\d\d)/(\d\d)/(\d{4})", tarjeta)
        lugar = re.search(r'ti-map-pin"></i>(.*?)</span>', tarjeta, re.S)
        if titulo and fecha:
            salida.append({"slug": slug, "titulo": limpio(titulo[1]) or "", "fecha": f"{fecha[3]}-{fecha[2]}-{fecha[1]}",
                           "lugar": limpio(lugar[1]) if lugar else ""})
    return salida


def emparejar_crono4sports(pasada: dict) -> tuple[str, list[Modalidad]] | None:
    """Ficha del evento con una tarjeta por carrera («8Km · 25 clasificados · Clasificaciones»); cada clasificación es
    una tabla HTML normal. Las «Por equipos» no se leen."""
    if "crono4sports" not in _listados:
        _listados["crono4sports"] = listado_crono4sports()
    e = emparejar(pasada, _listados["crono4sports"])
    if not e:
        return None
    ficha = f"https://crono4sports.com/resultados/evento/{e['slug']}"
    codigo = re.sub(r"<script.*?</script>|<svg.*?</svg>", "", pagina(ficha), flags=re.S)
    salida = []
    for m in re.finditer(r'href="(https://crono4sports\.com/resultados/(\d+))\?vista=clasificaciones"', codigo):
        trozo = codigo[max(0, m.start() - 1500):m.start()]
        tarjeta = limpio(trozo[trozo.find(">") + 1:]) or ""
        tarjeta = re.split(r"\bClasificaciones\b|\bVer\b", tarjeta)[-1]
        nombre = re.split(r"\s\d\d/\d\d/\d{4}", tarjeta)[0].strip()
        km = re.search(r"(\d+(?:[.,]\d+)?)\s*Km", tarjeta, re.I)
        if _NO_ES_GENERAL.search(nombre) or not permitido(m[1] + "?vista=clasificaciones"):
            continue
        paginas = [pagina(m[1] + "?vista=clasificaciones")]
        while f"gotoPage({len(paginas) + 1}," in paginas[-1] and len(paginas) < MAX_PAGINAS:  # de 50 en 50
            paginas.append(pagina(f"{m[1]}?vista=clasificaciones&page={len(paginas) + 1}"))
        corredores = tabla_html(*paginas)
        if corredores:
            salida.append(Modalidad(nombre, km_de(nombre, float(km[1].replace(",", ".")) if km else 0), corredores))
    salida = juntar(salida)
    if len(salida) == 1:
        salida[0].nombre = ""
    return ficha, salida


def listado_avaibook(listado: str) -> list[dict]:
    """Listado de resultados de un cronometrador en Avaibook Sports (lo que Tecnocrono enseña en su web)."""
    salida = []
    for bloque in re.split(r'<div id="tituloDescripcion">', pagina(listado))[1:]:
        href = re.search(r'href="(/inscripcion/[^/"]+/clasificaciones/)', bloque)
        fecha = re.search(r'itemprop="startDate" content="(\d{4}-\d{2}-\d{2})', bloque)
        titulo = re.search(r'<span itemprop="name">(.*?)</span>', bloque, re.S)
        lugar = re.search(r'itemprop="location".*?<span itemprop="name" content="([^"]*)"', bloque, re.S)
        if href and fecha and titulo:
            salida.append({"url": "https://www.avaibooksports.com" + href[1], "fecha": fecha[1], "titulo": limpio(titulo[1]) or "",
                           "lugar": lugar[1] if lugar else ""})
    return salida


def emparejar_tecnocrono(pasada: dict) -> tuple[str, list[Modalidad]] | None:
    if "tecnocrono" not in _listados:
        _listados["tecnocrono"] = listado_avaibook("https://www.avaibooksports.com/clasificaciones-tecnocrono.php?iframe=1")
    e = emparejar(pasada, _listados["tecnocrono"])
    return (e["url"], leer_inscripciones(e["url"])) if e else None


_MESES = {m: i for i, m in enumerate(["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"], 1)}


def listado_deportime() -> list[dict]:
    """Calendario de resultados de Deportime: cada evento con su día («12 Dic»); el año se confirma en su ficha."""
    codigo = re.sub(r"<script.*?</script>|<style.*?</style>", "", pagina("https://deportime.es/resultados/"), flags=re.S)
    codigo = re.sub(r'<(?!a class="mec-color-hover")[^>]*>', " ", codigo)  # solo quedan los enlaces a los eventos
    salida, dia = [], None
    for m in re.finditer(r'(\d{1,2})\s+(ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)\b|class="mec-color-hover"[^>]*aria-label="([^"]*)"'
                         r'[^>]*href="(https://deportime\.es/events/[^"]+)"', codigo, re.I):
        if m[1]:
            dia = (int(m[1]), _MESES[m[2].lower()])
        elif dia:
            salida.append({"titulo": html.unescape(m[3]), "url": m[4], "dia": dia})
    return salida


def emparejar_deportime(pasada: dict) -> tuple[str, list[Modalidad]] | None:
    """La ficha del evento enlaza sus PDF de clasificación (general, por categorías, infantil)."""
    if "deportime" not in _listados:
        _listados["deportime"] = listado_deportime()
    a, mes, dia = (int(x) for x in pasada["fecha"].split("-"))
    entradas = [{**e, "fecha": pasada["fecha"]} for e in _listados["deportime"] if e["dia"] == (dia, mes)]
    e = emparejar(pasada, entradas)
    if not e:
        return None
    ficha = pagina(e["url"])
    if f'"startDate": "{pasada["fecha"]}' not in ficha:  # mismo día, pero de otro año
        return None
    return e["url"], leer_pdfs(enlaces(ficha, e["url"], r"^https://deportime\.es/wp-content/uploads/\d{4}/\d{2}/[^/]*CLASIFICACION[^/]*\.pdf$"))


EMPAREJADORES = {"alcanzatumeta.es": emparejar_alcanzatumeta, "www.global-tempo.com": emparejar_global_tempo,
                 "crono4sports.com": emparejar_crono4sports, "tecnocrono.com": emparejar_tecnocrono,
                 "deportime.es": emparejar_deportime}


LECTORES = {"www.elitechip.net": leer_elitechip, "crono.sesca.es": leer_sesca,
            "www.dorsalchip.es": leer_dorsalchip, "www.lineadesalida.net": leer_lineadesalida,
            "www.cronofinisher.com": leer_cronofinisher, "www.atletismo-ext.com": leer_atletismo_ext,
            "fcatletisme.cat": leer_fcatletisme, "www.avaibooksports.com": leer_inscripciones,
            "inscripciones.croniussport.es": leer_inscripciones, "inscripciones.runvasport.es": leer_inscripciones}
# Lo que lee cada lector, para comprobarlo en el robots.txt de su web.
RUTAS = {"www.elitechip.net": ["/es/competiciones/x/clasificacion", "/api/competitions/1/results?idRoute=1"],
         "crono.sesca.es": ["/carrera/carrera-clasificacion/?idCarrera=1", "/carrera-clasificacion-listado/?idCarrera=1&evento=1"],
         "www.dorsalchip.es": ["/carrera/2026/1/1/x.aspx", "/cmsfiles/2026/1/x_META_META.json4"],
         "www.lineadesalida.net": ["/resultados/x", "/resultados/1/dameresultados/?tipo_equipo=0"],
         # Las de PDF comprueban además cada PDF con permitido(), también si está en otra web.
         "www.cronofinisher.com": ["/evento/x/", "/images/biblioteca_eventos/1/x.pdf"],
         "www.atletismo-ext.com": ["/es/actividad-1/x", "/descargar-actividad-1/resultados"],
         "fcatletisme.cat": ["/event/x/", "/wp-content/uploads/2026/11/resultat-x.pdf"],
         "www.avaibooksports.com": ["/inscripcion/x/clasificaciones/", "/inscripcion/x/resultados/x"],
         "inscripciones.croniussport.es": ["/inscripcion/x/clasificaciones/", "/inscripcion/x/resultados/x"],
         "inscripciones.runvasport.es": ["/inscripcion/x/clasificaciones/", "/inscripcion/x/resultados/x"],
         "alcanzatumeta.es": ["/resultados", "/uploads/resultados/x.pdf"],
         "www.global-tempo.com": ["/index.php", "/carreras.php?id=1", "/resultados/2026/x/x.clax"],
         "crono4sports.com": ["/resultados", "/resultados/evento/x", "/resultados/1?vista=clasificaciones"],
         # Tecnocrono publica sus clasificaciones en Avaibook Sports (se comprueba también ese robots.txt).
         "tecnocrono.com": ["/clasificaciones/"],
         "deportime.es": ["/resultados/", "/events/x/", "/wp-content/uploads/2026/11/CLASIFICACION-X.pdf"]}


def permitida(web: str) -> bool:
    return all(permitido(f"https://{web}{r}") for r in RUTAS[web])


def ya_publicado(archivo: str) -> dict | None:
    try:
        peticion = urllib.request.Request(PUBLICADO + quote(archivo), headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(peticion, timeout=30) as r:
            return json.loads(r.read())
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None


def quitar(datos: dict, nombres: set[str]) -> dict:
    i = datos["campos"].index("nombre")
    for m in datos["modalidades"]:
        m["corredores"] = [c for c in m["corredores"] if c[i].casefold() not in nombres]
    datos["modalidades"] = [m for m in datos["modalidades"] if m["corredores"]]
    return datos


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=None, help="como mucho, cuántas carreras leer de su web")
    ap.add_argument("--sin-publicado", action="store_true", help="no mirar lo ya publicado")
    a = ap.parse_args()

    retirados: dict[str, set[str]] = {}
    for carrera, nombre in json.loads(os.environ.get("CLASIFICACIONES_RETIRADOS") or "[]"):
        retirados.setdefault(carrera, set()).add(nombre.casefold())

    pasadas = json.loads((DATOS / "carreras.json").read_text("utf-8"))["pasadas"]
    publicado = {} if a.sin_publicado else (ya_publicado("indice.json") or {})
    shutil.rmtree(SALIDA, ignore_errors=True)
    SALIDA.mkdir(parents=True)

    permisos: dict[str, bool] = {}
    indice, leidas, fallos = {}, 0, 0
    for p in pasadas:
        r = p.get("resultados") or {}
        web = urlparse(r.get("url") or "").netloc
        por_listado = r.get("tipo") == "listado" and web in EMPAREJADORES
        if not por_listado and (r.get("tipo") != "carrera" or web not in LECTORES):
            continue
        datos = None
        if p["id"] in publicado and (date.today() - date.fromisoformat(p["fecha"])).days > DIAS_REPASO:
            datos = ya_publicado(f"{p['id']}.json")
        if datos is None and (a.max is None or leidas < a.max):
            leidas += 1
            try:
                if web not in permisos:
                    permisos[web] = permitida(web)
                    if not permisos[web]:
                        print(f"{web}: su robots.txt no lo permite; no se lee")
                if permisos[web] and por_listado:
                    hallada = EMPAREJADORES[web](p)
                    datos = a_dict(web, hallada[0], hallada[1]) if hallada else None
                elif permisos[web]:
                    datos = a_dict(web, r["url"], LECTORES[web](r["url"]))
            except Exception as error:  # una web rota no para a las demás
                fallos += 1
                permisos.setdefault(web, False)
                print(f"FALLO {p['id']}: {type(error).__name__}: {error}")
            # Si hoy falla o sale vacía, sigue valiendo la de ayer.
            if not (datos and datos["modalidades"]) and p["id"] in publicado:
                datos = ya_publicado(f"{p['id']}.json")
        if not datos:
            continue
        datos = quitar(datos, retirados.get(p["id"], set()))
        if not datos["modalidades"]:
            print(f"sin publicar aún: {p['id']}")
            continue
        (SALIDA / f"{p['id']}.json").write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), "utf-8")
        indice[p["id"]] = [len(m["corredores"]) for m in datos["modalidades"]]
        print(f"{p['id']}: " + ", ".join(f"{m['nombre'] or 'única'} {len(m['corredores'])}" for m in datos["modalidades"]))
    (SALIDA / "indice.json").write_text(json.dumps(indice, ensure_ascii=False), "utf-8")
    print(f"{len(indice)} clasificaciones, {sum(map(sum, indice.values()))} corredores, {fallos} fallos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
