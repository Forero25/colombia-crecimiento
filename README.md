# Colombia frente a sus gemelos

¿Le ha ido bien a Colombia? Depende de con quién se compare. Este proyecto busca a los países que más se parecen a Colombia por su estructura económica, compara su crecimiento desde 2000, pregunta si la creación de empresas y startups lo anticipa y pronostica los próximos años con un modelo evaluado hacia adelante.

- **Artículo:** [en español](https://nicolasforero.pages.dev/escritos/colombia-gemelos/) y [en inglés](https://nicolasforero.pages.dev/en/writing/colombia-twins/)
- **App interactiva:** `app.py` (Shiny for Python), publicada en [Posit Connect Cloud](https://01a1f2ea-37bd-6494-2069-7cdcd16b6f1c.share.connect.posit.cloud/).
- **Método y glosario:** [METODO.md](METODO.md)

## Lo que encontré

- **Gemelos:** con doce rasgos de 2015-2024 para 154 países, los gemelos estables de Colombia (entre los diez más cercanos en al menos el 75 % de 500 repeticiones) son Perú, Rusia, Ecuador, Brasil, Bolivia, Armenia, Jamaica y Kazajistán: economías de ingreso medio que dependen de materias primas, no Chile ni México.
- **Crecimiento:** el PIB por persona de Colombia creció 2,2 % al año entre 2000 y 2025, más que la mediana de América Latina (1,8 %) y un poco menos que sus gemelos (2,4 %). Para su punto de partida creció 0,64 puntos por año más de lo que predice una regresión de convergencia entre 146 países.
- **De dónde vino:** entre 1995 y 2023 la productividad total de los factores restó 0,22 puntos por año al producto por trabajador; el crecimiento vino del capital (+0,84) y del capital humano (+0,47). Entre 2010 y 2023 la productividad ya sumó +0,13.
- **Empresas nuevas:** Colombia registra 2,06 empresas nuevas por cada 1.000 adultos (2015-2022), 19 % más de lo esperado para su ingreso, y 20,6 desarrolladores activos de GitHub por cada 1.000 habitantes. Pero en un panel de 145 países con efectos fijos de país y año, crear más empresas no anticipa crecer más (coeficiente +0,005, valor p 0,99).
- **Pronóstico:** en la evaluación hacia adelante (2012-2024), el gradient boosting reduce 8 % el error del modelo ingenuo a un año, y quitarle las variables de emprendimiento no lo empeora. Para 2026 pronostica 1,3 % de crecimiento del PIB por persona, con un intervalo del 80 % de −2,6 % a 5,1 % que en la evaluación contuvo el valor real el 73 % de las veces.

Las cifras salen de `resultados/*.json` y cambian cuando el Banco Mundial actualiza sus series.

## Arquitectura

```
Banco Mundial (WDI, WGI) ─┐
Penn World Table 11.0 ────┤   ingesta/ (Python)        dbt/ (SQL probado)            analisis/ (Python)
RUES (datos.gov.co) ──────┼──> raw.* en PostgreSQL ──> staging.* ──> marts.panel ──> gemelos, crecimiento,   ──> resultados/*.json ──> app.py
GitHub Innovation Graph ──┘                                         marts.rues_anual   emprendimiento, pronóstico
```

- **Docker Compose:** `docker compose up --build --abort-on-container-exit` levanta PostgreSQL 16, espera a que esté listo y corre el pipeline completo (`correr.sh`). GitHub Actions lo ejecuta el día 2 de cada mes y guarda los resultados.
- **dbt:** modelos `staging` (países, indicadores, GitHub, RUES, PWT) y `marts` (panel país-año, universo de análisis, RUES anual), con 15 pruebas: unicidad, nulos, rangos plausibles y cobertura de la región. Las series que son un error de medición se excluyen en `dbt/seeds/exclusiones.csv`, cada una con su motivo, y si una prueba falla el pipeline imprime las filas que la rompen.
- **Pruebas en Python** (`tests/`): el método de gemelos recupera un clon, el panel detecta un efecto que existe y no inventa uno que no existe, el objetivo del pronóstico no filtra información del futuro y los resultados son coherentes (el modelo supera al ingenuo; el RUES agregado cuadra con Confecámaras). Para el crecimiento comparado (`tests/test_crecimiento.py`), economías sintéticas con respuesta conocida: la contabilidad recupera exactamente el aporte del capital, del capital humano y de la productividad en una economía Cobb-Douglas, la regresión de convergencia detecta la que existe y no inventa la que no, y los grupos usan la mediana, así que un caso extremo no los arrastra. La lectura de la API del Banco Mundial (`tests/test_banco_mundial.py`) se prueba con respuestas simuladas, sin red: quita los agregados regionales, recorre todas las páginas, descarta los valores vacíos, prueba el código nuevo de los indicadores de gobernanza (`GOV_WGI_`) y se detiene ante una respuesta inesperada en vez de escribir un archivo incompleto. La descarga del GitHub Innovation Graph (`tests/test_innovation_graph.py`) también se prueba sin red: reintenta ante un corte, rechaza una respuesta vacía, una página de error, columnas distintas a las que lee `cargar.py` o valores no numéricos, y si un archivo llega mal no deja uno a medias ni pisa la copia anterior. La Penn World Table (`tests/test_pwt.py`) se prueba con archivos sintéticos: reintenta, rechaza una página de error o una tabla sin las columnas del análisis o sin Colombia, y si DataverseNL no responde usa la copia de `pwt110.csv` del release `crudos`, revisada con las mismas reglas (la PWT 11.0 es una versión cerrada, así que es la misma tabla).

## Reproducir

Todo el pipeline, con descarga incluida (requiere Docker):

```sh
docker compose up --build --abort-on-container-exit --exit-code-from pipeline
```

Para no volver a descargar, baja `crudos.zip` del release [crudos](https://github.com/Forero25/colombia-crecimiento/releases/tag/crudos), descomprímelo dentro de `data/` (debe quedar `data/raw/`) y corre lo mismo con `DESCARGAR=0`. Los resultados quedan en `resultados/*.json` y `publicado/panel_resumido.csv`.

Solo las pruebas de Python, sin base de datos (las de resultados se saltan si no existe `resultados/`). El flujo «Pruebas» las corre en cada cambio de código, aunque alguna fuente de datos no responda:

```sh
pip install -r requirements-pipeline.txt
pytest -q
```

La app: `pip install -r requirements.txt && shiny run app.py`, que lee `resultados/*.json` y `publicado/panel_resumido.csv` (ya vienen en el repositorio). `python tests/humo_app.py` la abre en un navegador sin pantalla, recorre sus pestañas y falla si alguna muestra un error o deja una gráfica sin dibujar; el flujo «App» lo repite cuando cambian la app o sus datos.

## Lo que este proyecto no hace

- **No mide el capital de riesgo.** No hay datos abiertos por país; LAVCA y Crunchbase son de pago. Se cita como contexto, no entra en los modelos.
- **No prueba causalidad.** El panel con efectos fijos muestra asociaciones dentro de cada país a lo largo del tiempo; no descarta que un tercer factor mueva a la vez empresas y crecimiento.
- **No es un pronóstico oficial.** Los intervalos son anchos a propósito: el crecimiento de un país es difícil de predecir, y el modelo lo dice.
- **No publica datos personales.** Del RUES solo se piden conteos agregados a la API de datos.gov.co.
- **Las empresas nuevas no son startups.** La densidad del Banco Mundial cuenta sociedades de responsabilidad limitada nuevas, de cualquier tipo; es la mejor medida comparable entre países, no una medida de startups tecnológicas. Los desarrolladores en GitHub son una señal complementaria del ecosistema tecnológico.

## Fuentes y licencias

- Banco Mundial, World Development Indicators y Worldwide Governance Indicators (CC BY 4.0).
- Feenstra, Inklaar y Timmer, Penn World Table 11.0, DataverseNL (CC BY 4.0).
- Registro Único Empresarial y Social (RUES), datos.gov.co, conjunto c82u-588k (CC BY-SA 4.0).
- GitHub Innovation Graph (CC0).
- Confecámaras, informes de dinámica de creación de empresas (solo para validar).

Código bajo licencia MIT. José Nicolás Forero Urrego.
