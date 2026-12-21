"""Lector de clasificaciones en PDF y emparejado con listados, con datos inventados (nombres ficticios)."""
from nucleo.clasificacion import Corredor
from nucleo.clasificacion_pdf import cabecera, campo_de, tramos, valida

import clasificaciones as k


def palabras(top, *celdas):
    """Renglón de palabras como las da pdfplumber: (x0, texto) → dicts con x0, x1 y top."""
    salida = []
    for x0, texto in celdas:
        for trozo in texto.split():
            salida.append({"text": trozo, "x0": x0, "x1": x0 + 5 * len(trozo), "top": top})
            x0 += 5 * len(trozo) + 3
    return salida


X = {"pos": 10, "dorsal": 40, "nombre": 80, "club": 220, "cat": 340, "tiempo": 440, "ritmo": 500}


def fila(top, pos, dorsal, nombre, club, cat, tiempo):
    return palabras(top, (X["pos"], str(pos)), (X["dorsal"], str(dorsal)), (X["nombre"], nombre), (X["club"], club),
                    (X["cat"], cat), (X["tiempo"], tiempo), (X["ritmo"], "3'30\"/Km"))


def cab(top=50):
    return palabras(top, (X["pos"], "Pos"), (X["dorsal"], "Dorsal"), (X["nombre"], "Nombre Apellidos"), (X["club"], "Club"),
                    (X["cat"], "Categoría"), (X["tiempo"], "T. Oficial"), (X["ritmo"], "Ritmo"))


def test_campos_de_cabecera():
    assert [campo_de(t) for t in ("Pos", "P.CAT.", "Dorsal", "NOMBRE", "Equipo", "Categoría", "META", "T.Real", "Ritmo")] == [
        "puesto", "puesto_categoria", "dorsal", "nombre", "club", "categoria", "tiempo", "neto", None]
    columnas = cabecera(cab())
    assert [c for c, _, _ in columnas] == ["puesto", "dorsal", "nombre", "nombre", "club", "categoria", "tiempo", "tiempo", None]
    assert cabecera(palabras(10, (10, "Reglamento de la prueba"))) is None


def test_lee_y_valida():
    pagina = (palabras(10, (100, "CARRERA INVENTADA")) + palabras(30, (100, "CLASIFICACIÓN GENERAL")) + cab()
              + fila(70, 1, 101, "ANA FICTICIA SOL", "CLUB PRUEBA", "SENIOR Femenino", "00:35:10")
              + fila(85, 2, 102, "Luis Inventado", "", "MASTER A Masculino", "00:36:00")
              + fila(100, 3, 103, "Eva Falsa Mar", "CLUB PRUEBA", "SENIOR Femenino", "00:35:58")  # neto: baja 2 s
              + palabras(115, (220, "info@ejemplo.com")))
    ((titulo, cs),) = tramos([pagina])
    assert "GENERAL" in titulo
    assert [(c.puesto, c.nombre, c.tiempo, c.dorsal, c.sexo, c.categoria, c.club) for c in cs] == [
        (1, "Ana Ficticia Sol", 2110, "101", "F", "SENIOR", "Club Prueba"),
        (2, "Luis Inventado", 2160, "102", "M", "MASTER A", None),
        (3, "Eva Falsa Mar", 2158, "103", "F", "SENIOR", "Club Prueba")]


def test_tramos_de_categorias_y_ninos_fuera():
    general = cab() + [w for i in range(1, 6) for w in fila(60 + 10 * i, i, 100 + i, f"Persona Ficticia{'abcde'[i - 1]}", "", "SENIOR", f"00:3{i}:00")]
    por_categoria = cab(200) + [w for i in range(1, 4) for w in fila(210 + 10 * i, i, 100 + i, f"Persona Ficticia{'abcde'[i - 1]}", "", "SENIOR", f"00:3{i}:00")]
    ninos = palabras(290, (100, "SUB 10")) + cab(300) + [w for i in range(1, 4) for w in fila(310 + 10 * i, i, 300 + i, f"Peque Inventado{'xyz'[i - 1]}", "", "SUB10", f"00:0{i + 4}:00")]
    resultado = tramos([palabras(10, (100, "GENERAL")) + general + por_categoria, ninos])
    assert len(resultado) == 1 and len(resultado[0][1]) == 5


def test_validacion():
    c = lambda p, t: Corredor(puesto=p, nombre="X", tiempo=t)
    assert valida([c(1, 100), c(2, 110), c(3, 120)])
    assert not valida([c(1, 100), c(3, 110), c(4, 120)])  # salto de puesto
    assert not valida([c(1, 100), c(2, 300), c(3, 120)])  # baja más de un minuto
    assert not valida([c(1, 100), c(2, 110)])  # demasiado corta


def test_enlaces_y_exclusiones():
    codigo = ('<a href="/images/biblioteca_eventos/9/general-adultos.pdf">x</a><a href="/images/biblioteca_eventos/9/reglamento.pdf">r</a>'
              '<a href="/inscripcion/carrera-x/resultados/clas-general" target="_blank">CLAS GENERAL</a>'
              '<a href="/inscripcion/carrera-x/resultados/podium-cat-menores">PODIUM</a>')
    pdfs = k.enlaces(codigo, "https://www.ejemplo.com/evento/x/", r"/images/biblioteca_eventos/\d+/[^/]+\.pdf$")
    assert [u for u, _ in pdfs] == ["https://www.ejemplo.com/images/biblioteca_eventos/9/general-adultos.pdf",
                                    "https://www.ejemplo.com/images/biblioteca_eventos/9/reglamento.pdf"]
    otros = k.enlaces(codigo, "https://www.ejemplo.com/inscripcion/carrera-x/clasificaciones/", r"/resultados/[^/]+$")
    assert [bool(k._NO_ES_GENERAL.search(f"{u} {t}")) for u, t in pdfs + otros] == [False, True, False, True]


def test_emparejar_listado():
    entradas = [{"fecha": "2026-12-06", "titulo": "XX Media Maratón Villa Inventada", "lugar": "Villainventada, Murcia"},
                {"fecha": "2026-12-06", "titulo": "Carrera del Pavo de Otroslado", "lugar": "Otroslado, Murcia"},
                {"fecha": "2026-12-07", "titulo": "Media Maratón Villa Inventada", "lugar": "Villainventada"}]
    pasada = {"fecha": "2026-12-06", "nombre": "XX Media Maratón de Villainventada", "poblacion": "Villainventada"}
    assert k.emparejar(pasada, entradas) is entradas[0]
    assert k.emparejar({**pasada, "nombre": "Cross Escolar Distinto", "poblacion": "Lejos"}, entradas) is None


def test_wiclax():
    from nucleo.clasificacion import wiclax
    xml = ('<?xml version="1.0" encoding="utf-8"?><Epreuve nom="Carrera Inventada"><Parcours><Pcs nom="10K" distance="10000" />'
           '<Pcs nom="SUB 10" distance="1000" /></Parcours><Engages>'
           '<E d="1" n="FICTICIO PRUEBA, ANA" c="CLUB INVENTADO" x="F" ca="SENF" p="10K" />'
           '<E d="2" n="Luis Falso" c="" x="M" ca="SENM" p="10K" />'
           '<E d="3" n="Otro Retirado" x="M" ca="SENM" p="10K" />'
           '<E d="9" n="Peque Ficticio" x="M" ca="SUB10" p="SUB 10" /></Engages><Resultats>'
           "<R d=\"2\" t=\"00h41'10,5\" /><R d=\"1\" t=\"00h39'59,9\" /><R d=\"3\" t=\"Abandono\" /><R d=\"9\" t=\"00h05'00\" />"
           '</Resultats></Epreuve>').encode()
    (m,) = wiclax(xml)
    assert (m.nombre, m.km) == ("", 10.0)
    assert [(c.puesto, c.tiempo, c.dorsal, c.sexo, c.club) for c in m.corredores] == [
        (1, 2399, "1", "F", "Club Inventado"), (2, 2470, "2", "M", None)]


def test_tabla_html_por_cabeceras():
    from nucleo.clasificacion_pdf import tabla_html
    cab = "<tr><th></th><th>Pos.</th><th>Dorsal</th><th>Nombre</th><th>Cat.</th><th>Pos. cat.</th><th>Club</th><th>T. oficial</th><th>T. real</th></tr>"
    fila = lambda p, d, n, t: f"<tr><td></td><td>{p}</td><td>{d}</td><td>{n}</td><td>Senior fem.</td><td>1</td><td>CLUB X</td><td>{t}</td><td>—</td></tr>"
    pagina1 = f"<table><thead>{cab}</thead><tbody>{fila(1, 10, 'PRUEBA FICTICIA ANA', '00:39:12')}{fila(2, 11, 'Otra Inventada', '00:40:00')}</tbody></table>"
    pagina2 = f"<table><thead>{cab}</thead><tbody>{fila(3, 12, 'Tercera Falsa', '00:41:00')}</tbody></table>"
    cs = tabla_html(pagina1, pagina2)
    assert [(c.puesto, c.nombre, c.tiempo, c.sexo, c.categoria, c.club) for c in cs][:1] == [
        (1, "Prueba Ficticia Ana", 2352, "F", "Senior", "Club X")]
    assert len(cs) == 3 and tabla_html(pagina2) == []  # sin el 1 y el 2 no cuadra
