import json
from datetime import date, datetime
from pathlib import Path

from fuentes import carmonapaez
from nucleo import circuitos, normalizar as nz, resultados
from nucleo.modelo import Carrera, Fuente

RAIZ = Path(__file__).resolve().parents[1]
HOY, HASTA = date(2026, 12, 18), date(2028, 1, 20)


def _carrera(nombre, fecha, poblacion="Enix", provincia="Almería", modalidad="asfalto", **k):
    return Carrera(nombre=nombre, fecha=fecha, fuente=Fuente("dorsalchip", "https://d.es/x"), poblacion=poblacion,
                   provincia=provincia, modalidad=modalidad, **k)


def _datos(*pruebas, ident="c"):
    return {"circuitos": [{"id": ident, "nombre": "Circuito", "organiza": "Diputación", "provincia": "Almería",
                           "url": "https://c.es", "temporada": 2026, "pruebas": list(pruebas)}]}


ENIX = {"nombre": "III Carrera Popular de Enix", "fecha": "2026-03-21", "poblacion": "Enix", "provincia": "Almería", "distancias_km": [8]}


def test_estima_la_proxima_edicion_bien_senalada():
    nuevas, _ = circuitos.aplicar([], _datos(ENIX), HOY, HASTA)
    c = nuevas[0]
    assert (c.fecha, c.nombre, c.fecha_estimada) == (date(2027, 3, 20), "Carrera Popular de Enix", True)
    assert c.fecha.weekday() == date(2026, 3, 21).weekday()
    assert c.calidad == "dudoso" and c.prueba == "c:enix"
    assert c.a_dict(datetime(2026, 12, 18))["estado"] == "desconocido"


def test_la_fecha_de_verdad_quita_la_estimada():
    real = _carrera("IV Carrera Popular de Enix", date(2027, 4, 3))
    nuevas, lista = circuitos.aplicar([real], _datos(ENIX), HOY, HASTA)
    assert nuevas == [] and real.prueba == "c:enix" and not real.fecha_estimada
    publicado = circuitos.publicar(lista, {id(real): "id-real"})
    assert publicado[0]["pruebas"][0]["id"] is None and publicado[0]["pruebas"][0]["proxima"] == "id-real"


def test_no_confunde_asfalto_y_montana_ni_dos_de_la_capital():
    trail = _carrera("Trail de Enix", date(2027, 3, 20), modalidad="trail")
    assert len(circuitos.aplicar([trail], _datos(ENIX), HOY, HASTA)[0]) == 1
    califas = {"nombre": "Carrera 10K los Califas", "fecha": "2026-04-19", "poblacion": "Córdoba", "provincia": "Córdoba"}
    otra = _carrera("Carrera Puente Romano", date(2027, 4, 18), "Córdoba", "Córdoba")
    assert len(circuitos.aplicar([otra], _datos(califas), HOY, HASTA)[0]) == 1


def test_prueba_firme_que_nadie_tiene():
    moguer = {"nombre": "Carrera Fin de Año de Moguer", "fecha": "2026-12-19", "poblacion": "Moguer", "provincia": "Huelva"}
    nuevas, _ = circuitos.aplicar([], _datos(moguer), HOY, HASTA)
    assert not nuevas[0].fecha_estimada and nuevas[0].calidad == "fuente"


def test_nochevieja_no_se_mueve():
    assert circuitos.proxima_edicion(date(2026, 12, 31)) == date(2027, 12, 31)


def test_circuitos_json_esta_bien():
    datos = json.loads((RAIZ / "circuitos.json").read_text())["circuitos"]
    assert len({c["id"] for c in datos}) == len(datos)
    for c in datos:
        assert c["url"].startswith("https://") and c["pruebas"]
        for p in c["pruebas"]:
            date.fromisoformat(p["fecha"])
            assert nz.provincia(p["provincia"]) == p["provincia"], p


def test_sin_edicion():
    assert nz.sin_edicion("XII CxM Mamut de Padul 2027") == "CxM Mamut de Padul"
    assert nz.sin_edicion("42ª San Silvestre Cordobesa") == "San Silvestre Cordobesa"
    assert nz.sin_edicion("10K Huelva") == "10K Huelva"


def test_enlace_a_la_clasificacion():
    e = resultados.enlace
    assert e([("elitechip", "https://www.elitechip.net/es/competiciones/x-2026")])["url"].endswith("/x-2026/clasificacion")
    assert e([("sesca", "https://crono.sesca.es/carrera/?idCarrera=920&nombre=x")])["url"] == \
        "https://crono.sesca.es/carrera/carrera-clasificacion/?idCarrera=920"
    assert e([("tecnocrono", "https://www.avaibooksports.com/listado-tecnocrono.php")])["tipo"] == "listado"
    assert e([("faa", "https://atletismofaa.es/x")]) is None
    # Gana la que lleva a la clasificación de la carrera, aunque no sea la primera.
    assert e([("tecnocrono", "https://t.es"), ("dorsalchip", "https://www.dorsalchip.es/carrera/a.aspx")])["tipo"] == "carrera"


def test_ya_corridas_sin_datos_personales_y_60_dias():
    from recolectar import ya_corridas
    base = {"id": "a", "nombre": "A", "fuentes": [{"id": "dorsalchip", "url": "https://www.dorsalchip.es/carrera/a.aspx"}], "precios": [1]}
    anterior = {"carreras": [{**base, "fecha": "2026-12-17"}, {**base, "id": "b", "fecha": "2026-12-18"}],
                "pasadas": [{**base, "id": "c", "fecha": "2026-10-01"}, {**base, "id": "d", "fecha": "2026-11-20"}]}
    r = ya_corridas(anterior, HOY)
    assert [x["id"] for x in r] == ["a", "d"] and "precios" not in r[0]
    assert r[0]["resultados"]["url"].endswith("#PanelResultados")


def test_carmonapaez():
    carreras, descartes = carmonapaez.leer((RAIZ / "tests/muestras/carmonapaez.html").read_bytes())
    sevillana = next(c for c in carreras if "Sevillana" in c.nombre)
    assert (sevillana.fecha, sevillana.poblacion, sevillana.provincia) == (date(2026, 12, 27), "Sevilla", "Sevilla")
    assert any("Cómpeta" == c.poblacion for c in carreras)
    assert descartes
