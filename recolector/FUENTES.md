# Fuentes de carreras (investigación del 16/11/2026)

> **Desde el 16/11/2026 Racebell es de toda España:** las 52 provincias (`nucleo/normalizar.py`) y la comunidad de cada carrera. Las fuentes andaluzas siguen igual; RockTheSport, Sportmaniacs, Cronofinisher, Gesconchip, Alcanza tu Meta y Ruta 091 ya no descartan lo de fuera de Andalucía.

Sacado de buscar dónde se inscribe cada carrera que nos faltaba los findes 21–22/11 y 28–29/11 frente a running.life. «Hecho» = ya tiene lector.

| Fuente | Zona | Listado | Cierre de inscripción | Andaluzas próximas | Estado |
|---|---|---|---|---|---|
| Dorsalchip | Málaga, Cádiz, Granada, Córdoba | API JSON `publicapi.dorsalchip.es/api/ProximosEventos` | Sí, exacto | ~50 | Hecho |
| Tecnocrono (AvaiBook) | Sierra de Cádiz, Sevilla | `avaibooksports.com/listado-tecnocrono.php` | Sí | ~20 | Hecho |
| Sesca | Cádiz | `crono.sesca.es/` | PDF | ~5 | Hecho |
| Global-Tempo | Granada, Almería, Córdoba | portada + fichas `carreras.php?id=N` (hay fichas ocultas: se sondean los id) | PDF | ~15 | Hecho |
| FAA | Toda Andalucía | `atletismofaa.es/carreraspopulares/` | En el cartel | ~25 | Hecho |
| **Gesconchip** | Cádiz, Sevilla, Málaga, Jaén | `gesconchip.es/proximas-pruebas` (HTML; `data-fecha`/`data-hora` de cierre o cambio de tarifa) | Sí | ~33 | Hecho |
| **Corredores Populares** | Sevilla, Córdoba | `corredorespopulares.es/inscripciones.php` (NO usar `/calendario/`: es agregador). robots prohíbe `/*?*` | Sí | ~12 | Hecho |
| **Cronius Sport** (AvaiBook) | Huelva, norte de Sevilla | portada `croniussport.es` (bloques fecha + `imPopUpWin('…/inscripcion/<slug>/')`); fichas AvaiBook con JSON-LD y «Plazo de inscripción Del … al …» | Sí | ~11 | Hecho |
| **Inscrik** | Almería, Granada, Jaén | portada `inscrik.com/`; fichas `/evento/<slug>/` con JSON-LD. robots prohíbe `/api/` | `validFrom` de ofertas | ~11 | Hecho |
| **Deportime** | Jaén (+ Córdoba, Cádiz) | `deportime.es/proximas-carreras/` (Modern Events Calendar); ficha con JSON-LD | Estado (Agotado/Registro) | ~13 | Hecho |
| **Runnink** | Cádiz | `runnink.com/calendario/` (sin www). robots: Crawl-delay 10 | — | ~12 | Hecho |
| **Todofondo** (Diputación Almería) | Almería | `todofondo.net/prueba/proximas/` | Estado | ~6 | Hecho |
| **Alcanza tu Meta** | Levante almeriense | `alcanzatumeta.es/calendario` (`<time datetime>`, `.atmc-where`, cierre) | Sí | ~4 | Hecho |
| **Sportmaniacs** | España (Huelva, Sevilla, Jaén, Cádiz) | `sportmaniacs.com/es/races?page=N` (nombre, fecha, localidad) + JSON-LD de la ficha (provincia). Se recuerda la provincia de cada ficha en `datos/sportmaniacs-provincias.json` para no reabrirla. robots prohíbe `/app`, `/results`, `/rankings` | — | ~10 | Hecho |
| **Ola! Rivers** | Málaga, Cádiz, Córdoba, Almería, Sevilla | `olarivers.com/proximas-pruebas/` (provincia, lugar, tipo y fin de inscripción en `data-date`) | Sí | ~20 | Hecho |
| **Cronofinisher** | Extremadura (+ Cádiz, Jaén, Huelva) | `cronofinisher.com/calendario/` + `/calendario//pg=N/` (GET) | «Hasta: dd-mm-aaaa» | ~6 | Hecho |
| **Time2Run** | Jaén, Granada, Córdoba, Sevilla | `time2run.es/eventos-proximos/` (nombre, fecha, categoría) + JSON-LD de la ficha en RockTheSport si la enlaza. Sin provincia: se deduce del nombre o queda pendiente | De RockTheSport | ~3 | Hecho |
| **TuCarrera.es** | Almería | `tucarrera.es/api/events.php` (el JSON que pinta su directorio) | — | ~3 | Hecho |
| **Ruta 091** | Circuito Policía Nacional | `ruta091.es/carreras` (Córdoba y Écija; las demás son de fuera) | En el reglamento | 2 | Hecho |
| FAA Live (calendario federado) | Toda Andalucía (circuitos provinciales de campo a través: Sevilla, Jaén, Cádiz/Jerez…) | `web.faalive.com/Calendar`: app Blazor que pide los datos a `manager.faalive.com`; sin HTML que leer | — | ~10/finde en temporada de cross | Pendiente (ver nota) |
| **Montur Eventos** | Almería (Albox, Chirivel) | `montureventos.com/proximos-eventos/` (WordPress, `data-title`/`data-city-name`/`data-category`/`data-date` y hora en el pie). Se quitan senderismo y marchas | — | ~6 (CxM con meses de antelación) | Hecho (16/11) |
| **Cruzando la Meta** | Almería, Granada, Jaén, Sevilla | `cruzandolameta.es/pruebas/` (tarjetas por mes; lugar «… (Provincia)»; municipio del lugar o del nombre). Inscribe en Inscrik pero publica antes | «Cierra el …» (día) | ~14 | Hecho (16/11) |
| RockTheSport | España | sitemap `events-es.xml` filtrado por municipios andaluces (`datos/municipios-andalucia.json`, de Wikipedia) + JSON-LD de cada ficha; desde el 16/11 también las fichas sin municipio en el nombre (300 nuevas por pasada, recordadas en `rockthesport-vistos.json`); robots prohíbe `/api/` | `validThrough` | ~2–5 | Hecho |
| RunRun Sports | — | sin listado | — | — | Descartada |

Notas:
- La «Carrera por la No Violencia de Género» de Jaén (22/11) está **cancelada** (CSIF, 10/11: el Patronato suspendió las carreras de noviembre por falta de Policía Local), aunque Deportime la sigue mostrando como «Agotado».
- Fechas que los agregadores dan mal: Santiponce y Cross Pinar del Rey son el 22/11 según la inscripción oficial (no el 29).
- Dónde se inscribe cada carrera que faltaba el finde 28–29/11: Ultra Maratón Costa de Almería → TuCarrera.es;
  Caras Nortes Skyrace → Time2Run (inscripción en RockTheSport); CxM Sierra Albarracín → Ola! Rivers (inscripción en
  Tecnocrono, ya cerrada, por eso no sale en el listado de AvaiBook); Campo a Través Sierra Ahillos (Alcaudete) →
  Sportmaniacs; Circuito Diputación de Sevilla de Campo a Través (Mairena del Alcor) → FAA Live
  (`web.faalive.com/ch/2026/14549/`); Cross Popular Ciudad de Jerez → circuito provincial de Jerez (FAA, sin página
  propia encontrada); Duatlón Contrarreloj por Equipos El Ejido → Federación Andaluza de Triatlón / RockTheSport.
- FAA Live: el calendario de competiciones federadas de la FAA (incluye los circuitos provinciales de cross) solo se
  ve con su app web; leerlo exigiría usar la API interna de `manager.faalive.com`, que no está documentada. Pendiente
  de decidir si se pide permiso a la FAA o se busca otra vía.
- Las carreras híbridas (Hyrox, «Hybrid Race», categoría «fitness») se descartan en `nucleo/normalizar.py`.


## Carreras anunciadas (`anunciadas.json`, desde el 16/11/2026)
Las plataformas solo publican una carrera al abrir la inscripción (1–3 meses antes). Para ver las grandes con más
tiempo (medias, maratones, ultras), Claude apunta a mano la fecha de la próxima edición sacada de su web **oficial**
(`fuentes/anunciadas.py`). Cuando una plataforma la publica, se une y manda la plataforma. Las que solo tienen fecha en
agregadores van con `fecha_provisional` y sin web oficial no se publican. Revisarlas cada mes: `sin_fecha` dice cuáles
faltan por anunciar. El calendario de la RFEA (`atletismorfea.es/calendario`) se probó y solo trae las de nivel nacional.

## Lectores por zonas (17/11/2026)
Cinco búsquedas en paralelo, una por zona; robots.txt revisado en cada web. Detalle en el docstring de cada lector.

| Zona | Lectores (`fuentes/`) | Carreras a pie (próx. 45–60 días) |
|---|---|---|
| Cataluña | `hsports` (9hSports), `xipgroc` (Championchip Catalunya), `fca` (Federació Catalana, API WordPress), `iter5` (Lleida), `cursescat` (Girona), `cronosports` (Maresme, con cierre). Ayuda común `cataluna.py` (947 municipios, catalán→castellano) | ~68 únicas |
| C. Valenciana y Murcia | `crono4sports` (con cierre), `fdmvalencia`, `facv` (Federación), `lineadesalida` (Cartagena), `dorsal21` (BabelSport). Ayuda `levante.py` | ~37 |
| Madrid y Castillas | `youevent` (con cierre), `fam` (Federación de Madrid), `orycronsport` (Salamanca/Ávila), `timingsys` (Cuenca/Ciudad Real), `dipualba` (Diputación de Albacete) | ~43 |
| Norte | `kirolprobak` (País Vasco, con cierre), `fga` (Federación Galega), `go321` (321Go, Asturias; id «321go»), `fcatle` (Cantabria, iCal), `cronelec` (Asturias), `fnaf` (Navarra) | ~55 |
| Islas, Aragón, Extremadura | `elitechip` (Baleares, API, con cierre), `faib` (Federació Balear), `atletismoaragon`, `faex` (Extremadura), `gesport` (Tenerife, AvaiBook) | ~70 |

Descartadas por robots.txt (`Disallow: /`): Toptime, inscripcions.cat, dsport.cat, Championchip Norte (ccnorte), Ideaticket.
Con 403 a robots: Federación Asturiana, Federación Canaria, `/calendario/` de Cronelec. Con reto antibots (no se salta):
Deporticket/Chipserena, Depor Chip. Solo por JS/POST o con token: Cronorunner (Valencia; API pública de su web, pendiente
de decidir), H&J Crono, Trackingsport (Gran Canaria), Carreiras Galegas (la cubre la FGA), FEEC.
Pendiente en `nucleo/`: buscar municipio sin provincia en toda España (hoy solo Andalucía); «marcha» no debería
descartar «carrera y marcha solidaria»; catalán/gallego/euskera en `clasificar`; `avaibook` con `strict=False` y `?lang=es`.
- **Cronorunner** (17/11, con permiso del usuario): `fuentes/cronorunner.py` lee la API pública de su web
  (`inscripciones.cronorunner.com/api/public/events`): ~16 carreras de pueblos de Valencia (Horta, Camp de Túria, Ribera).
- **Mychip** (17/11, con permiso del usuario): `fuentes/mychip.py` lee por POST la API que pinta `www.mychip.es`
  (sin robots.txt): ~42 carreras de la Safor, la Ribera, la Marina y l'Alcoià (Lliga de Muntanya València Sud, Circuit
  Trail Marina, Lliga CxM de la FEMECV). La respuesta trae campos internos (claves de inscripción en directo): `recortar`
  se queda solo con lo público antes de guardar nada. Copia sus eventos de RockTheSport, así que la mayoría se unen.

## Circuitos, fecha estimada y clasificaciones (18/12/2026)

- `circuitos.json`: 16 circuitos andaluces leídos a mano de su calendario oficial (cada uno lleva su `url`): populares de
  Córdoba, Huelva, Jaén, Almería y Sevilla10, cross de Huelva y Sevilla y las copas y ligas de montaña (FADMES). Los
  populares de Granada y Málaga no están: no se encontró un calendario oficial completo. Los id con «_» son pruebas
  sueltas que no se enseñan como circuito. **Se actualiza a mano** cuando sale el calendario de cada temporada.
- `nucleo/circuitos.py`: empareja cada prueba con la carrera ya recogida; si no está, la añade (nunca manda sobre una
  plataforma). De las ya corridas crea la edición siguiente a +364 días con `fecha_estimada: true`; desaparece sola al
  salir la de verdad (margen de 45 días).
- `fuentes/carmonapaez.py`: calendario del Club Carmona Páez.
- `nucleo/resultados.py`: dirección de la clasificación oficial de cada plataforma (`carrera` = directa, `listado` = su
  lista de clasificaciones). Solo da el enlace.
- `nucleo/clasificacion.py`: pasa las clasificaciones oficiales públicas a un formato único para la app (decisión de
  Juande, 18/12/2026), categorías infantiles incluidas si la web las publica. **Los archivos con nombres no van a git.**
  Hay lector de EliteChip y Sesca (sus robots.txt lo permiten; se comprueba en cada pasada).
- `clasificaciones.py`: las lee a diario y las deja en `datos/clasificaciones/` (fuera de git) para publicarlas en
  Cloudflare Pages. El paso del workflow está apagado hasta crear la variable del repositorio `CLASIFICACIONES` = `si`.
  Para quitar a alguien: secreto `CLASIFICACIONES_RETIRADOS` (formato en el propio archivo) y borrar en Cloudflare los
  despliegues anteriores, que siguen accesibles por su dirección propia.
  Cruzando la Meta queda fuera: su `/resultados/robots.txt` prohíbe `/resultados/api`.
- `pasadas` en la salida: las corridas en los últimos 60 días, sacadas de la pasada anterior.
- Sin confirmar en web oficial y por eso fuera: Nerja, Estepona, Cártama, Montilla, Arriate, Alcalá la Real, Cañada
  Rosal, Posadas, Aguilar, San Fernando (17/01), Alicún, Málaga (24/01) y Arquillos.

## Distancias (20/12/2026)
- RockTheSport y Sportmaniacs publican la distancia fuera del JSON-LD: la lee `nucleo/distancias.py`. RockTheSport dice
  también el deporte: lo que es ciclismo, triatlón, natación o esquí sale del calendario.
- A las demás carreras sin distancia se les abre su propia ficha (`nucleo/completar_distancias.py`), si el robots.txt lo
  permite, y se recuerda en `datos/distancias-fichas.json`. Solo se guardan los kilómetros.
- No la escriben en la ficha (cartel o PDF): Fetacyl, FGA, FAIB, Cronorunner, FAEX y casi toda Gesconchip y Dorsalchip.
- Medido: de 439 de 1.606 carreras con distancia a 933 de 1.534 (sin los 72 eventos de otros deportes).

## Carreras que faltaban frente a otro calendario (21/12/2026)
Se midió qué carreras salían en otro calendario y no en Racebell (solo como pista: no se copia nada de él). Lectores nuevos:

| Fuente | Zona | Listado | Notas |
|---|---|---|---|
| **Masatletismo Inscripciones** (`masatletismo`) | Córdoba, Sevilla | `masatletismoinscripciones.com/carreras` + ficha de cada prueba (Fecha, Hora, Provincia, Localidad, Distancia). robots prohíbe /admin/, /api/, /pago/, /mi-cuenta/ | Fuera senderismo, nordic, dorsal 0, menores e híbridas. ~20 pruebas |
| **Atletismo Vélez** (`atletismovelez`) | Vélez-Málaga, Torre del Mar, Arenas | `atletismovelez.es/carreras/` (pestaña «Próximas», fecha en el extracto) + cabecera de la ficha (hora, km) | 4 carreras del club |
| **GoTrail** (`gotrail`) | Toda España (trail, montaña, cross, alguna urbana) | `gotrail.run/calendario-montana/espana?page=N`: JSON-LD `ItemList` (fecha, localidad, coordenadas, distancias en la descripción). Provincia por el municipio del INE | Es un calendario-agregador: en `duplicados.py` pierde frente a cualquier otra fuente. Se descartan las localidades con nombre castellanizado que no casan con el INE (Yurre, Mieres…) |

Descartadas: **FAA Live** (`web.faalive.com`) sigue siendo una app Blazor que solo lee la API interna de `manager.faalive.com`
(nada en el HTML). `masatletismo.com` (blog) y `clubcarmonapaez`, `cruzandolameta`, `deportime`, `time2run` ya estaban.
