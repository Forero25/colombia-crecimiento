#!/bin/sh
# Pipeline completo: ingesta -> carga a PostgreSQL -> dbt (modelos y pruebas) -> análisis -> pruebas de Python.
set -e
if [ "${DESCARGAR:-1}" = "1" ]; then
  python ingesta/banco_mundial.py
  python ingesta/innovation_graph.py
  python ingesta/pwt.py
  python ingesta/rues.py
fi
python ingesta/cargar.py
# En subshell: con `cd dbt && dbt build && cd ..`, set -e no se activa si dbt falla (el fallo queda en medio de una
# lista &&), el script seguía en dbt/ y moría después con un ModuleNotFoundError que escondía la causa real.
if ! (cd dbt && dbt build --profiles-dir .); then
  python ingesta/fallas_dbt.py || true
  exit 1
fi
python -W ignore -m analisis.correr
pytest -q -W ignore
