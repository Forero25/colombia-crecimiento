"""Pruebas de la descarga del GitHub Innovation Graph (ingesta/innovation_graph.py) con respuestas simuladas, sin red."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingesta"))
import innovation_graph as ig  # noqa: E402


def _csv(metrica, filas=(("10", "CO", "2020", "1"), ("12", "CO", "2020", "2"))):
    lineas = [f"{metrica},iso2_code,year,quarter"] + [",".join(f) for f in filas]
    return ("\n".join(lineas) + "\n").encode()


def _buenos():
    return {ig.BASE + a: _csv(a.removesuffix(".csv")) for a in ig.ARCHIVOS}


def test_guarda_los_cuatro_archivos_validos(tmp_path):
    resp = _buenos()
    ig.main(destino=str(tmp_path), pedir=lambda url: resp[url])
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(ig.ARCHIVOS)
    assert (tmp_path / "developers.csv").read_bytes() == resp[ig.BASE + "developers.csv"]


def test_columnas_coinciden_con_las_que_lee_cargar():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingesta"))
    cargar = pytest.importorskip("cargar")
    for a in ig.ARCHIVOS:
        tabla = "raw.gh_" + a.removesuffix(".csv")
        ruta, cols = cargar.TABLAS[tabla]
        assert ruta.endswith(a)
        assert [c.split()[0] for c in cols.split(", ")] == [a.removesuffix(".csv"), "iso2_code", "year", "quarter"]


def test_acepta_columnas_en_otro_orden_y_bom():
    contenido = "\ufeffyear,quarter,iso2_code,developers\n2020,1,CO,10\n".encode()
    assert ig.validar("developers.csv", contenido) == 1


@pytest.mark.parametrize("contenido, motivo", [
    (b"", "vacío"),
    (b"developers,iso2_code,year,quarter\n", "ninguna fila"),
    (b"<!DOCTYPE html><html>404: Not Found</html>", "faltan las columnas"),
    (b"devs,iso2_code,year,quarter\n10,CO,2020,1\n", "faltan las columnas"),
    (b"developers,iso2_code,year,quarter\nmuchos,CO,2020,1\n", "no numérico"),
    (b"developers,iso2_code,year,quarter\n10,CO\n", "no numérico"),
    (b"\xff\xfe\x00", "UTF-8"),
])
def test_rechaza_respuestas_que_no_son_el_csv_esperado(contenido, motivo):
    with pytest.raises(SystemExit, match=motivo):
        ig.validar("developers.csv", contenido)


def test_un_archivo_malo_no_deja_rastro_ni_pisa_el_anterior(tmp_path):
    (tmp_path / "repositories.csv").write_bytes(b"version anterior")
    resp = _buenos()
    resp[ig.BASE + "repositories.csv"] = b"<html>error</html>"
    with pytest.raises(SystemExit, match="repositories.csv"):
        ig.main(destino=str(tmp_path), pedir=lambda url: resp[url])
    assert (tmp_path / "repositories.csv").read_bytes() == b"version anterior"
    assert not list(tmp_path.glob("*.tmp"))


def test_pedir_reintenta_y_luego_se_detiene(monkeypatch):
    llamadas = []

    def falla(req, timeout):
        llamadas.append(req.full_url)
        raise OSError("sin red")

    monkeypatch.setattr(ig.urllib.request, "urlopen", falla)
    with pytest.raises(SystemExit, match="No se pudo leer"):
        ig.pedir("https://ejemplo/x.csv", intentos=3, espera=0)
    assert len(llamadas) == 3


def test_pedir_se_recupera_tras_un_fallo(monkeypatch):
    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b"ok"

    intentos = iter([OSError("corte"), _Resp()])

    def a_veces(req, timeout):
        r = next(intentos)
        if isinstance(r, Exception):
            raise r
        assert "colombia-crecimiento" in req.get_header("User-agent")
        return r

    monkeypatch.setattr(ig.urllib.request, "urlopen", a_veces)
    assert ig.pedir("https://ejemplo/x.csv", intentos=3, espera=0) == b"ok"
