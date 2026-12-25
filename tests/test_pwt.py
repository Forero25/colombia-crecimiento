"""Pruebas de la descarga de la Penn World Table (ingesta/pwt.py) con archivos .dta sintéticos, sin red."""
import io
import sys
import zipfile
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


def _zip(csv: bytes, ruta=pwt.RUTA_RESPALDO):
    """Bytes de un crudos.zip sintético con un solo archivo."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(ruta, csv)
    return b.getvalue()


def _csv(**cambios):
    df = pd.read_stata(io.BytesIO(_dta(**cambios)))
    return df.to_csv(index=False).encode("utf-8")


def _sin_red():
    raise SystemExit("No se pudo leer https://dataverse.nl/api/access/datafile/554030")


def test_si_dataverse_no_responde_usa_la_copia_del_release(tmp_path, capsys):
    pwt.main(destino=str(tmp_path), pedir=_sin_red, respaldo=lambda: _zip(_csv()))
    df = pd.read_csv(tmp_path / "pwt110.csv")
    assert list(df.columns) == pwt.COLS and len(df) == 2
    assert "release" in capsys.readouterr().err


def test_la_copia_del_release_se_revisa_igual(tmp_path):
    with pytest.raises(SystemExit, match="labsh"):
        pwt.main(destino=str(tmp_path), pedir=_sin_red, respaldo=lambda: _zip(_csv(labsh=None)))
    with pytest.raises(SystemExit, match="COL"):
        pwt.leer_respaldo(_zip(_csv(countrycode=["MEX", "CHN"])))
    assert not (tmp_path / "pwt110.csv").exists()


def test_un_zip_sin_la_tabla_detiene_la_ingesta():
    with pytest.raises(SystemExit, match="pwt110.csv"):
        pwt.leer_respaldo(_zip(b"x", ruta="raw/otro.csv"))
    with pytest.raises(SystemExit, match="pwt110.csv"):
        pwt.leer_respaldo(b"<html>Not Found</html>")


def test_con_dataverse_disponible_no_toca_el_release(tmp_path):
    def no_llamar():
        raise AssertionError("no debía pedir el release")
    pwt.main(destino=str(tmp_path), pedir=lambda: _dta(), respaldo=no_llamar)
    assert (tmp_path / "pwt110.csv").exists()


def test_la_copia_real_del_release_pasa_las_revisiones():
    """Con red: baja crudos.zip del release y comprueba que la copia de respaldo sirve. Sin red, se salta."""
    try:
        contenido = pwt.pedir(pwt.RESPALDO, intentos=1)
    except SystemExit:
        pytest.skip("sin acceso al release")
    df = pwt.leer_respaldo(contenido)
    assert (df["countrycode"] == "COL").sum() > 0 and df["year"].min() == 1950
