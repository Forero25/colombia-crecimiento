"""Pruebas de la descarga de la Penn World Table (ingesta/pwt.py) con archivos .dta sintéticos, sin red."""
import io
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingesta"))
import pwt  # noqa: E402


def _dta(**cambios):
    """Bytes de un .dta sintético con las columnas de pwt.COLS (y una de sobra que no se guarda)."""
    d = {c: [1.0, 2.0] for c in pwt.COLS}
    d |= {"countrycode": ["COL", "CHN"], "country": ["Colombia", "China"], "year": [2019, 2019], "sobra": [0, 0]}
    d |= cambios
    d = {k: v for k, v in d.items() if v is not None}
    b = io.BytesIO()
    pd.DataFrame(d).to_stata(b, write_index=False)
    return b.getvalue()


def test_guarda_solo_las_columnas_del_analisis(tmp_path):
    pwt.main(destino=str(tmp_path), pedir=lambda: _dta())
    df = pd.read_csv(tmp_path / "pwt110.csv")
    assert list(df.columns) == pwt.COLS and len(df) == 2


def test_columnas_coinciden_con_las_que_lee_cargar():
    cargar = pytest.importorskip("cargar")
    ruta, cols = next(v for v in cargar.TABLAS.values() if v[0].endswith("pwt110.csv"))
    assert [c.split()[0] for c in cols.split(", ")] == pwt.COLS


def test_se_detiene_si_falta_una_columna(tmp_path):
    with pytest.raises(SystemExit, match="labsh"):
        pwt.main(destino=str(tmp_path), pedir=lambda: _dta(labsh=None))
    assert not (tmp_path / "pwt110.csv").exists()


def test_se_detiene_si_no_esta_colombia():
    with pytest.raises(SystemExit, match="COL"):
        pwt.leer(_dta(countrycode=["MEX", "CHN"]))


def test_no_toma_una_pagina_de_error_como_datos():
    with pytest.raises(SystemExit, match="dta"):
        pwt.leer(b"<html><body>Service Unavailable</body></html>")


def test_reintenta_con_espera_creciente(monkeypatch):
    llamadas, esperas = [], []

    def falla(req, timeout):
        llamadas.append(req.full_url)
        raise OSError("Network is unreachable")
    monkeypatch.setattr(pwt.urllib.request, "urlopen", falla)
    monkeypatch.setattr(pwt.time, "sleep", esperas.append)
    with pytest.raises(SystemExit, match="dataverse"):
        pwt.pedir(intentos=3, espera=10)
    assert llamadas == [pwt.URL] * 3 and esperas == [10, 20]


def test_se_recupera_tras_un_corte(monkeypatch):
    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    respuestas = iter([OSError("Network is unreachable"), Resp(b"contenido")])

    def urlopen(req, timeout):
        r = next(respuestas)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(pwt.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(pwt.time, "sleep", lambda s: None)
    assert pwt.pedir() == b"contenido"
