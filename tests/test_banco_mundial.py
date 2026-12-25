"""Pruebas de la lectura de la API del Banco Mundial (ingesta/banco_mundial.py) con respuestas simuladas, sin red."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingesta"))
import banco_mundial as bm  # noqa: E402


def _obs(iso3, anio, valor, pais_id=None):
    return {"countryiso3code": iso3, "country": {"id": pais_id or iso3[:2]}, "date": str(anio), "value": valor}


class _API:
    """Responde según la URL y guarda las que se pidieron."""

    def __init__(self, respuestas):
        self.respuestas, self.pedidas = respuestas, []

    def __call__(self, url, intentos=4):
        self.pedidas.append(url)
        for clave, resp in self.respuestas.items():
            if clave in url:
                return resp
        raise AssertionError(f"URL no simulada: {url}")


def test_paises_quita_los_agregados(monkeypatch):
    pais = lambda i, region: {"id": i, "iso2Code": i[:2], "name": i, "region": {"value": region},
                              "incomeLevel": {"value": "Upper middle income"}, "latitude": "4.6", "longitude": "-74.1"}
    monkeypatch.setattr(bm, "pedir", _API({"/country?": [{"pages": 1}, [pais("COL", "Latin America & Caribbean"),
                                                                        pais("LCN", "Aggregates"), pais("CHL", "Latin America & Caribbean")]]}))
    assert [p["iso3"] for p in bm.paises()] == ["COL", "CHL"]


def test_indicador_recorre_todas_las_paginas_y_descarta_vacios(monkeypatch):
    api = _API({
        "&page=2": [{"pages": 2}, [_obs("CHL", 2020, 1.5), _obs("", 2021, 2.0, pais_id="XK")]],
        "indicator/NY.GDP.MKTP.KD.ZG": [{"pages": 2}, [_obs("COL", 2020, -7.2), _obs("COL", 2021, None)]],
    })
    monkeypatch.setattr(bm, "pedir", api)
    filas = bm.indicador("NY.GDP.MKTP.KD.ZG", 2)
    # el valor vacío se descarta; sin código iso3 se usa el id del país
    assert filas == [("COL", "NY.GDP.MKTP.KD.ZG", 2020, -7.2), ("CHL", "NY.GDP.MKTP.KD.ZG", 2020, 1.5),
                     ("XK", "NY.GDP.MKTP.KD.ZG", 2021, 2.0)]
    assert all(isinstance(a, int) and isinstance(v, float) for _, _, a, v in filas)
    assert len(api.pedidas) == 2 and "source=2" in api.pedidas[0] and "date=1990:2026" in api.pedidas[0]


def test_gobernanza_prueba_el_codigo_nuevo_y_guarda_el_viejo(monkeypatch):
    api = _API({
        "indicator/GOV_WGI_GE.EST": [{"pages": 1}, [_obs("COL", 2022, -0.1)]],
        "indicator/GE.EST": [{"message": [{"id": "120", "value": "Invalid value"}]}],
    })
    monkeypatch.setattr(bm, "pedir", api)
    assert bm.indicador("GE.EST", 3) == [("COL", "GE.EST", 2022, -0.1)]
    assert len(api.pedidas) == 2


def test_respuesta_inesperada_detiene_la_descarga(monkeypatch):
    monkeypatch.setattr(bm, "pedir", _API({"indicator/": [{"message": [{"id": "175", "value": "Indicator archived"}]}]}))
    with pytest.raises(SystemExit, match="Respuesta inesperada"):
        bm.indicador("NY.GDP.MKTP.KD.ZG", 2)  # en WDI no hay código alternativo
    with pytest.raises(SystemExit, match="Respuesta inesperada"):
        bm.indicador("GOV_WGI_GE.EST", 3)  # y el nuevo de gobernanza no se vuelve a prefijar


def test_main_escribe_los_tres_archivos(monkeypatch, tmp_path):
    monkeypatch.setattr(bm, "INDICADORES", {"NY.GDP.MKTP.KD.ZG": (2, "Crecimiento del PIB (%)"), "GE.EST": (3, "Efectividad del gobierno")})
    monkeypatch.setattr(bm, "paises", lambda: [{"iso3": "COL", "iso2": "CO", "pais": "Colombia", "region": "LAC",
                                               "ingreso": "UMC", "lat": "4.6", "lon": "-74.1"},
                                              {"iso3": "CIV", "iso2": "CI", "pais": "Côte d'Ivoire", "region": "SSF",
                                               "ingreso": "LMC", "lat": "5.3", "lon": "-4.0"}])
    monkeypatch.setattr(bm, "indicador", lambda cod, fuente: [("COL", cod, 2020, 1.0)])
    bm.main(str(tmp_path))
    assert (tmp_path / "banco_mundial.csv").read_text(encoding="utf-8").splitlines() == [
        "iso3,indicador,anio,valor", "COL,NY.GDP.MKTP.KD.ZG,2020,1.0", "COL,GE.EST,2020,1.0"]
    assert (tmp_path / "indicadores.csv").read_text(encoding="utf-8").splitlines()[1:] == [
        "NY.GDP.MKTP.KD.ZG,WDI,Crecimiento del PIB (%)", "GE.EST,WGI,Efectividad del gobierno"]
    assert (tmp_path / "paises.csv").read_text(encoding="utf-8").splitlines()[0] == "iso3,iso2,pais,region,ingreso,lat,lon"
    # paises.csv en UTF-8, el que espera ingesta/cargar.py, sea cual sea la codificación del sistema
    assert "CIV,CI,Côte d'Ivoire,SSF".encode("utf-8") in (tmp_path / "paises.csv").read_bytes()
