"""Lectores de clasificaciones. Todos los corredores son inventados."""
import json

from nucleo.clasificacion import Modalidad, a_dict, elitechip, km_de, nombre_propio, recorridos_elitechip, segundos, sesca


def test_tiempos():
    assert [segundos(t) for t in ("00:29:16:080", "0:33:52", "23:30", "1:45:30.2")] == [1756, 2032, 1410, 6330]
    assert [segundos(t) for t in ("", None, "119", "1:75:10", "0:00")] == [None] * 5


def test_nombres():
    assert nombre_propio("ANA MARÍA DE LA FUENTE") == "Ana María de la Fuente"
    assert nombre_propio("Ana McGil") == "Ana McGil"


def test_elitechip():
    base = {"col3": "ANA GIL PONS", "dorsal": 138, "genero": 2, "categoria": "Absoluta", "posicionCat": 1, "searchClub": "CLUB INVENTADO"}
    r = elitechip([{**base, "posicion": 2, "col11": "23:30/23:28"}, {**base, "posicion": 1, "totalTiempoTicks": 1320000}, {**base, "posicion": 3, "retirado": True}])
    assert [(c.puesto, c.tiempo, c.neto) for c in r] == [(1, 1320, None), (2, 1410, 1408)]
    assert (r[1].nombre, r[1].sexo, r[1].club, r[1].dorsal) == ("Ana Gil Pons", "F", "Club Inventado", "138")


def test_elitechip_busca_la_columna_del_tiempo():
    # En una media, col11 es el ritmo y col10 el tiempo; los parciales llevan el puesto delante.
    media = {"col3": "ANA GIL", "posicion": 1, "col8": "2-05:31 / 05:26", "col10": "1:15:22/1:15:17", "col11": "03:34"}
    sin_terminar = {"col3": "EVA GIL", "posicion": 2, "col11": "##37:27/37:20", "totalTiempoTicks": 18000}
    assert [(c.tiempo, c.neto) for c in elitechip([media, sin_terminar])] == [(4522, 4517)]
    # Sin neto: tiempo, ritmo y diferencia sueltos.
    assert elitechip([{"col3": "ANA GIL", "posicion": "2", "col8": "1-49:05", "col9": "58:00", "col10": "03:24", "col11": "01:10"}])[0].tiempo == 3480


def test_distancia():
    assert [km_de(n, m) for n, m in (("CxM Puig Roig - 22K", 31.1), ("Mitja Marató X", 21.09), ("Cursa 7,5 km", 0), ("Cursa", 7.8), ("Cursa", 0))] == [22, 21.0975, 7.5, 7.8, None]


def test_elitechip_recorridos():
    def r(i, **k): return {"idCompeticion": 9, "id": i, "detalle": f"Cursa {i}", "tramos": [{"distanciaAcumulada": 0}, {"distanciaAcumulada": 21097}], **k}
    estado = json.dumps({"a": {"recorridos": {"1": {"inscritos": 3}}}, "b": {"recorridos": {"1": r(1), "2": r(2, ocultarNombres=True), "3": r(3, tramos=[]), "4": r(4, detalle="10 horas - Individual"), "5": r(5, detalle="Carrera Patinaje 12Km")}}}, separators=(",", ":"))
    pagina = f"<script>self.__next_f.push([1,{json.dumps(estado)}])</script>"
    assert [(x["id"], x["competicion"], x["km"]) for x in recorridos_elitechip(pagina)] == [(1, 9, 21.097), (3, 9, None)]
    assert recorridos_elitechip("<html></html>") == []


def test_sesca():
    fila = "<tr><td>2</td><td>1</td><td>ANA</td><td>GIL PONS</td><td>CLUB INVENTADO</td><td>123</td><td>00:29:54:481</td><td>Ver</td></tr>"
    r = sesca(f"<table><tr><th>Pos.</th></tr>{fila}</table>")
    assert [(c.puesto, c.nombre, c.tiempo, c.dorsal, c.puesto_categoria) for c in r] == [(2, "Ana Gil Pons", 1794, "123", 1)]


def test_formato_para_la_app():
    r = elitechip([{"col3": "ANA GIL", "posicion": 1, "col11": "22:00/21:58"}])
    d = a_dict("elitechip", "https://x.es", [Modalidad("5K", 5, r), Modalidad("Vacía", None, [])])
    assert len(d["modalidades"]) == 1
    assert dict(zip(d["campos"], d["modalidades"][0]["corredores"][0]))["nombre"] == "Ana Gil"
