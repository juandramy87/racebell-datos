"""Distancias y deporte de las fichas de RockTheSport y Sportmaniacs."""
from fuentes import jsonld
from nucleo import distancias as d


def rts(marcas, tarifas="", descripcion="", nombre="Prueba de Pueblo"):
    spans = "".join(f'<span class="bg-x-1 rounded">{m}</span>' for m in marcas)
    filas = "".join(f"<p>{n}</p><p>€<!-- -->{p}</p>" for n, p in tarifas or [])
    return (f'<link href="https://web.rockthesport.com/x"><script type="application/ld+json">{{"@type":"SportsEvent","name":"{nombre}",'
            f'"startDate":"2027-02-21T10:00:00","location":{{"address":{{"addressRegion":"Sevilla"}}}},"description":"{descripcion}"}}</script>'
            f'<div class="flex flex-wrap gap-2">{spans}</div><div><h3 class="a">Organiza</h3></div><h2>Inscripción y Tarifas</h2>{filas}'
            '<script>{"10k":"10K","half_marathon":"Media Maratón"}</script>')


def test_rockthesport_etiquetas_y_tarifas():
    assert d.de_ficha(rts(["Running/Atletismo", "10KM", "5KM", "Media Maratón"]))["km"] == [5, 10, 21.097]
    # La tarifa es más exacta que la etiqueta (32 y no 30); las infantiles y marchas no cuentan.
    t = [("INFANTIL 3K", 5), ("10 KM", 20), ("20 km", 23), ("32 km", 36), ("MARCHA 7 km", 8)]
    assert d.de_ficha(rts(["Running/Atletismo", "10KM", "20KM", "30km"], t))["km"] == [10, 20, 32]
    assert d.de_ficha(rts(["Running/Atletismo", "Otros"]))["km"] == []


def test_rockthesport_descripcion():
    km = lambda t: d.de_ficha(rts(["Running/Atletismo", "Otros"], descripcion=t))["km"]  # noqa: E731
    assert km("Una carrera de 10 km con 45 obstáculos") == [10]
    assert km("La distancia será de 5,4 km") == [5.4]
    assert km("Habrá avituallamiento en los 5 km y corte en el km 12 km de la carrera a 10 km/h") == []
    assert km("La carrera sale del pueblo, a 8 km de la capital") == []


def test_sportmaniacs():
    def fila(n, k): return (f'<h2 class="event-title"> {n} <div class="extra-info"> <span class="event-time">x</span> '
                            f'<span class="event-distance"><span class="icon-distance"></span> {k}</span> </div> </h2>')
    assert d.de_ficha(fila("ABSOLUTA", "5.06km") + fila("INFANTILES", "3km") + fila("SENDERISMO", "7km") + fila("TRAIL", "15km"))["km"] == [5.06, 15]


def test_recortar_conserva_lo_leido_y_nada_mas():
    corta = jsonld.recortar(rts(["Trail"], [("25K", 25)]).encode())
    assert b"Organiza" not in corta
    c, _ = jsonld.leer_ficha(corta, "https://web.rockthesport.com/es/event/x", "rockthesport")
    assert c.distancias_km == [25]


def test_otro_deporte_fuera():
    leer = lambda dep, nombre: jsonld.leer_ficha(rts([dep, "Gravel"], nombre=nombre), "u", "rockthesport")[0]  # noqa: E731
    assert leer("Ciclismo", "The Ruta 2027") is None
    assert leer("Natacion", "Swim 100x100") is None
    assert leer("Trail", "The Ruta 2027") is not None
    assert leer("Ciclismo", "San Silvestre de Pueblo") is not None  # mal etiquetada: manda el nombre


def test_pagina_cualquiera():
    assert d.de_pagina("<p>09:00 salida TRAIL 19.5K</p><p>19,5K · Desde 31,00 €</p><p>09:00 salida SENDERISMO 11K</p>") == [19.5]
    assert d.de_pagina("<p>DISTANCIA: 4.000 metros en la prueba absoluta</p>") == [4]
    assert d.de_pagina("<b>ADULTOS</b> Distancia: 5 Km. <b>INFANTILES</b> Distancia: 1000 m.") == [5]
    assert d.de_pagina("<p>con una distancia de 5.250 metros y, a 200 metros de la salida, 6.4 km/h</p>") == [5.25]
    assert d.de_pagina("<nav>Carrera 10K Sevilla</nav><p>Mayores 8K <i>expand_more</i></p>") == [8]
    assert d.de_pagina("<p>Salida a las 10:00. Viento 12 km/h. Aparcamiento a 3 km</p>") == []


def test_completar_recuerda_y_respeta(tmp_path):
    from datetime import date, timedelta
    from nucleo.completar_distancias import completar
    from nucleo.modelo import Carrera, Fuente
    hoy, ruta, pedidas = date(2026, 12, 20), tmp_path / "r.json", []
    nuevas = lambda: [Carrera(nombre=n, fecha=hoy, fuente=Fuente("x", f"https://{w}/{n}"))  # noqa: E731
                      for n, w in (("a", "si.es"), ("b", "si.es"), ("c", "no.es"))]

    def bajar(url):
        pedidas.append(url)
        return [10.0] if url.endswith("/a") else []
    pase = lambda dia: (cs := nuevas(), completar(cs, dia, bajar=bajar, permitida=lambda u, _: "no.es" not in u, ruta=ruta))[0]  # noqa: E731
    assert [c.distancias_km for c in pase(hoy)] == [[10.0], [], []]
    assert pedidas == ["https://si.es/a", "https://si.es/b"]
    assert pase(hoy + timedelta(days=1))[0].distancias_km == [10.0] and len(pedidas) == 2
    pase(hoy + timedelta(days=7))
    assert pedidas[2:] == ["https://si.es/b"]  # a la semana solo se vuelve a mirar la que no la decía


def test_la_marato_de_tv3_no_es_un_maraton():
    from nucleo.normalizar import distancias_del_nombre
    assert distancias_del_nombre("19a Sant Silvestre Montblanquina Per la Marató 3cat") == []
    assert distancias_del_nombre("III Marató Les Useres (43k)") == [42.195, 43.0]
