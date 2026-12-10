"""Pruebas de la matriz de rasgos y de la estabilidad de los gemelos (analisis/gemelos.py), con datos sintéticos."""
import numpy as np
import pandas as pd
import pytest

from analisis.gemelos import RASGOS, estabilidad, matriz

BASE = {"pib_pc_ppa": np.exp(9.0), "agro_pib": 8.0, "manufactura_pib": 12.0, "servicios_pib": 60.0, "comercio_pib": 40.0,
        "inversion_pib": 20.0, "export_combustibles": 30.0, "export_minerales": 10.0, "pob_15_64": 67.0, "urbana": 80.0,
        "credito_pib": 45.0, "efectividad_gobierno": 0.0, "calidad_regulatoria": 0.2, "estado_derecho": -0.4,
        "control_corrupcion": -0.2, "internet": 70.0}


def _panel():
    filas = []
    for iso, ingreso, cambios in [
        ("COL", "Ingreso mediano alto", {}),
        ("AAA", "Ingreso mediano alto", {"agro_pib": 4.0}),
        ("BBB", "Ingreso mediano alto", {"agro_pib": None, "export_combustibles": None, "export_minerales": None}),
        ("CCC", "Ingreso alto", {"agro_pib": 1.0}),
        ("DDD", "Ingreso alto", {"agro_pib": None}),
        # Faltan cinco de los doce rasgos: cobertura de 7/12 < 75 %, queda fuera.
        ("EEE", "Ingreso bajo", {k: None for k in ("agro_pib", "manufactura_pib", "servicios_pib", "credito_pib", "internet")}),
    ]:
        for anio in (2014, 2015, 2016):
            f = dict(BASE, iso3=iso, anio=anio, pais=iso, region="R", ingreso=ingreso, latinoamerica=iso == "COL")
            f.update(cambios)
            if iso == "COL":
                f["inversion_pib"] = {2014: 100.0, 2015: 18.0, 2016: 22.0}[anio]  # 2014 cae fuera de la ventana
            filas.append(f)
    return pd.DataFrame(filas)


def test_matriz_promedia_la_ventana_y_construye_los_rasgos():
    m, info, _ = matriz(_panel(), 2015, 2016)
    assert list(m.columns) == list(RASGOS)
    assert m.loc["COL", "inversion_pib"] == pytest.approx(20.0)
    assert m.loc["COL", "log_pib_pc"] == pytest.approx(9.0)
    assert m.loc["COL", "materias_primas"] == pytest.approx(40.0)  # combustibles + minerales
    assert m.loc["COL", "instituciones"] == pytest.approx(-0.1)    # promedio de los cuatro indicadores del WGI
    assert info.loc["COL", "latinoamerica"]


def test_matriz_excluye_paises_con_poca_cobertura_e_imputa_por_nivel_de_ingreso():
    m, _, imputados = matriz(_panel(), 2015, 2016)
    assert "EEE" not in m.index and len(m) == 5
    # Sin ningún dato de exportaciones, las materias primas quedan vacías (no en cero) y se imputan.
    assert imputados == 3  # agricultura y materias primas de BBB, agricultura de DDD
    assert m.loc["BBB", "materias_primas"] == pytest.approx(40.0)
    # Agricultura: mediana de su mismo nivel de ingreso (COL 8 y AAA 4 -> 6; CCC 1 -> 1).
    assert m.loc["BBB", "agro_pib"] == pytest.approx(6.0)
    assert m.loc["DDD", "agro_pib"] == pytest.approx(1.0)
    assert m.notna().all().all()


def test_estabilidad_entre_cero_y_uno_y_el_clon_siempre_aparece():
    rng = np.random.default_rng(5)
    m = pd.DataFrame(rng.normal(size=(40, 12)), index=[f"P{i}" for i in range(39)] + ["COL"], columns=list(RASGOS))
    m.loc["CLON"] = m.loc["COL"] + 0.01
    e = estabilidad(m, "COL", n=5, reps=60)
    assert "COL" not in e.index
    assert e.between(0, 1).all()
    assert e.index[0] == "CLON" and e.iloc[0] >= 0.9  # aparece siempre que no lo sacan del remuestreo
    # En promedio cada repetición elige 5 gemelos entre los países disponibles.
    assert e.sum() * 0.9 * 60 == pytest.approx(5 * 60, rel=0.15)
