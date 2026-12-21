"""Lectores añadidos el 21/12/2026 por las carreras que nos faltaban (Masatletismo, GoTrail, Atletismo Vélez)."""
from datetime import date

from fuentes import atletismovelez, gotrail, masatletismo
from tests.test_lectores import buscar, muestra


def test_masatletismo_listado_y_ficha():
    enlaces = masatletismo.enlaces(muestra("masatletismo.html"))
    assert len(enlaces) >= 30
    ficha = muestra("masatletismo-ficha.html")
    carreras, descartes = masatletismo.leer(muestra("masatletismo.html"), descargar_ficha=lambda u: ficha)
    assert any("SENDERISMO" in d for d in descartes) and any("HYBRID" in d for d in descartes)
    assert any("MENORES" in d for d in descartes)
    c, motivo = masatletismo.leer_ficha(ficha, "https://x")
    assert motivo is None
    assert (c.fecha, c.hora, c.poblacion, c.provincia, c.distancias_km) == (
        date(2026, 12, 27), "11:30", "Montilla", "Córdoba", [5.0])


def test_masatletismo_distancias_y_municipio():
    assert masatletismo.distancias("21,400 METROS DESNIVEL 250+/250-") == [21.4]
    assert masatletismo.distancias("6 KM, 4KM Y 2KM") == [2.0, 4.0, 6.0]
    assert masatletismo.distancias("14 KM +600 METROS DE DESNIVEL") == [14.0]
    assert masatletismo.municipio("Complejo Rural Montes Comunales Adamuz") == ("Adamuz", "Córdoba")
    assert masatletismo.municipio("Plaza de España ( Paseo del Coso ) de Lucena") == ("Lucena", "Córdoba")


def test_gotrail_lista_json_ld():
    pagina = muestra("gotrail.html")
    carreras, descartes = gotrail.leer(lambda u: pagina, hasta=date(2026, 12, 31))
    c = buscar(carreras, "Pliego")
    assert (c.fecha, c.poblacion, c.provincia, c.distancias_km) == (date(2026, 12, 26), "Pliego", "Murcia", [7.0, 10.0, 22.0])
    assert c.coords
    assert buscar(carreras, "Majadahonda").provincia == "Madrid"
    assert len({c.fuente.url for c in carreras}) == len(carreras)  # sin repetidas
    assert any("sin provincia" in d for d in descartes)


def test_atletismovelez_proximas():
    ficha = muestra("atletismovelez-ficha.html")
    carreras, _ = atletismovelez.leer(muestra("atletismovelez.html"), descargar_ficha=lambda u: ficha)
    assert len(carreras) == 4
    trail = buscar(carreras, "Bentomiz")
    assert (trail.fecha, trail.poblacion, trail.provincia) == (date(2027, 2, 21), "Arenas", "Málaga")
    media = buscar(carreras, "Media Maratón")
    assert (media.fecha, media.poblacion) == (date(2027, 5, 1), "Vélez-Málaga")
    torre = buscar(carreras, "Torre del Mar")
    assert (torre.fecha, torre.hora, torre.distancias_km) == (date(2027, 2, 28), "09:30", [10.0])
