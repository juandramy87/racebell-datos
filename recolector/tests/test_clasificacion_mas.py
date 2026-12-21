"""Lectores de Dorsalchip y Línea de Salida, con datos inventados (nombres ficticios)."""
from nucleo.clasificacion import dorsalchip, eventos_lineadesalida, lineadesalida, metas_dorsalchip


def test_dorsalchip_rutas_de_meta():
    pagina = ("<a href='#' ruta='cmsfiles\\2026\\12\\abc_ESTACION1_KM5.json4' nombrepunto='ESTACION1' id='ESTACION1' class='VerControlDePaso' >KM5</a>"
              "<a href='#' ruta='cmsfiles\\2026\\12\\abc_META_META.json4' nombrepunto='META' id='META' class='VerControlDePaso' >META</a>"
              "<a href='#' ruta='cmsfiles\\2026\\12\\abc_META_META_FEMENINOS.json4' id='META' class='VerControlDePasoModalidad' >FEMENINOS</a>")
    assert metas_dorsalchip(pagina) == ["cmsfiles/2026/12/abc_META_META.json4"]


def fila(pos, nombre, tiempo, prueba, cat=1, pen=""):
    return {"posicion": str(pos), "dorsal": str(100 + pos), "nombre": nombre, "club": "CLUB FICTICIO", "tiempo": tiempo,
            "prueba": prueba, "posicionprueba": str(cat), "penalizacion": pen}


def test_dorsalchip_separa_distancias():
    filas = [fila(1, "ANA PRUEBA EJEMPLO", "00:17:25.05", "5KM SENIOR Femenino"),
             fila(2, "Luis Inventado Pérez", "00:33:10.00", "10KM SENIOR Masculino"),
             fila(3, "EVA FICTICIA", "00:19:00.00", "5KM SUB12 Femenino", 2),
             fila(4, "Pepe Falso", "00:40:00.00", "10KM MST 35-44 Masculino", pen="SI")]
    m = {x.nombre: x for x in dorsalchip(filas)}
    assert list(m) == ["10KM", "5KM"] and m["10KM"].km == 10
    assert [(c.puesto, c.nombre, c.tiempo, c.sexo, c.categoria) for c in m["5KM"].corredores] == [
        (1, "Ana Prueba Ejemplo", 1045, "F", "SENIOR"), (2, "Eva Ficticia", 1140, "F", "SUB12")]
    assert len(m["10KM"].corredores) == 1 and m["10KM"].corredores[0].club == "Club Ficticio"


def test_dorsalchip_sin_distancia_quita_menores_y_tiempos_rotos():
    filas = [fila(1, "Uno Ficticio", "00:13:24.85", "GENERAL Masculino"), fila(2, "Niño Ficticio", "00:14:00.00", "ALEVIN Masculino"),
             fila(3, "Dos Ficticia", "00:20:00.00", "VETERANO Femenino"), fila(4, "Tres Ficticio", "5124095576030:05:55.21", "SENIOR Masculino")]
    (m,) = dorsalchip(filas)
    assert m.nombre == "" and m.km is None
    assert [(c.puesto, c.nombre) for c in m.corredores] == [(1, "Uno Ficticio"), (2, "Dos Ficticia")]


def test_lineadesalida():
    pagina = ('<select name="formSelectEvento" id="formSelectEvento" class="form-select">'
              '<option value="11" >\n Carrera 10K\n</option><option value="12" > Carrera 5K </option></select>')
    assert eventos_lineadesalida(pagina) == [(11, "Carrera 10K"), (12, "Carrera 5K")]
    filas = [{"dorsal": 7, "nombre": "MARÍA", "apellidos": "INVENTADA SOLA", "sexo": 2, "posicion": 2, "pos_categoria": 1,
              "categoria": "SNF", "club": None, "tiempo_final": "00:34:44", "tiempo_real": "00:34:40"},
             {"dorsal": 3, "nombre": "Juan", "apellidos": "Ficticio", "sexo": 1, "posicion": 1, "pos_categoria": 1,
              "categoria": "SNM", "club": "Club Prueba", "tiempo_final": "00:33:32", "tiempo_real": "00:33:30"},
             {"dorsal": 9, "nombre": "Retirado", "apellidos": "Falso", "sexo": 1, "posicion": 0, "tiempo_final": "DNF"}]
    c = lineadesalida(filas)
    assert [(x.puesto, x.nombre, x.tiempo, x.neto, x.sexo, x.dorsal) for x in c] == [
        (1, "Juan Ficticio", 2012, 2010, "M", "3"), (2, "María Inventada Sola", 2084, 2080, "F", "7")]
