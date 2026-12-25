"""Lectura de los CSV crudos antes del COPY a PostgreSQL (ingesta/cargar.py), sin base de datos."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingesta"))
import cargar  # noqa: E402


def test_columnas_por_nombre_aunque_cambie_el_orden(tmp_path):
    ruta = tmp_path / "pwt.csv"
    ruta.write_text("year,countrycode,hc,extra\n2019,COL,2.5,x\n2020,COL,,y\n", encoding="utf-8")
    assert list(cargar.filas(str(ruta), ["countrycode", "year", "hc"])) == [["COL", "2019", "2.5"], ["COL", "2020", None]]


def test_si_falta_una_columna_se_detiene_en_vez_de_correr_los_valores(tmp_path):
    ruta = tmp_path / "pwt.csv"
    ruta.write_text("countrycode,year,hc\nCOL,2019,2.5\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="avh"):
        list(cargar.filas(str(ruta), ["countrycode", "year", "avh", "hc"]))

