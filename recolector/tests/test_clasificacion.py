"""Lectores de clasificaciones. Todos los corredores son inventados."""
from nucleo.clasificacion import Modalidad, a_dict, elitechip, nombre_propio, segundos, sesca


def test_tiempos():
    assert [segundos(t) for t in ("00:29:16:080", "0:33:52", "23:30", "1:45:30.2")] == [1756, 2032, 1410, 6330]
    assert [segundos(t) for t in ("", None, "119", "1:75:10", "0:00")] == [None] * 5


def test_nombres():
    assert nombre_propio("ANA MARÍA DE LA FUENTE") == "Ana María de la Fuente"
    assert nombre_propio("Ana McGil") == "Ana McGil"


def test_elitechip():
    base = {"col3": "ANA GIL PONS", "dorsal": 138, "genero": 2, "categoria": "Absoluta", "posicionCat": 1, "searchClub": "CLUB INVENTADO"}
    r = elitechip([{**base, "posicion": 2, "col11": "23:30/23:28"}, {**base, "posicion": 1, "col11": "22:00"}, {**base, "posicion": 3, "retirado": True}])
    assert [(c.puesto, c.tiempo, c.neto) for c in r] == [(1, 1320, None), (2, 1410, 1408)]
    assert (r[1].nombre, r[1].sexo, r[1].club, r[1].dorsal) == ("Ana Gil Pons", "F", "Club Inventado", "138")


def test_sesca():
    fila = "<tr><td>2</td><td>1</td><td>ANA</td><td>GIL PONS</td><td>CLUB INVENTADO</td><td>123</td><td>00:29:54:481</td><td>Ver</td></tr>"
    r = sesca(f"<table><tr><th>Pos.</th></tr>{fila}</table>")
    assert [(c.puesto, c.nombre, c.tiempo, c.dorsal, c.puesto_categoria) for c in r] == [(2, "Ana Gil Pons", 1794, "123", 1)]


def test_formato_para_la_app():
    r = elitechip([{"col3": "ANA GIL", "posicion": 1, "col11": "22:00"}])
    d = a_dict("elitechip", "https://x.es", [Modalidad("5K", 5, r), Modalidad("Vacía", None, [])])
    assert len(d["modalidades"]) == 1
    assert dict(zip(d["campos"], d["modalidades"][0]["corredores"][0]))["nombre"] == "Ana Gil"
