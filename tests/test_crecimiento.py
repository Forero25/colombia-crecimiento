"""Pruebas de analisis/crecimiento.py con economías sintéticas cuya respuesta se conoce de antemano."""
import numpy as np
import pandas as pd
import pytest

from analisis.crecimiento import contabilidad, convergencia, grupos, por_periodo, trayectoria


def _economia_cobb_douglas(paises, desde=1995, hasta=2023, alfa=0.4):
    """Producto por trabajador y = A · k^alfa · h^(1-alfa), con tasas de crecimiento (en %) fijas por país.

    Con esa función, el crecimiento de y es exactamente gA + alfa·gk + (1-alfa)·gh, así que la contabilidad
    debe devolver cada parte sin error."""
    filas = []
    for iso3, (ga, gk, gh) in paises.items():
        for t, anio in enumerate(range(desde, hasta + 1)):
            empleo = 10.0 * np.exp(0.015 * t)
            ptf = np.exp(ga / 100 * t)
            k = 50.0 * np.exp(gk / 100 * t)
            h = 2.0 * np.exp(gh / 100 * t)
            y = ptf * k ** alfa * h ** (1 - alfa)
            filas.append({"iso3": iso3, "anio": anio, "pib_real": y * empleo, "capital_real": k * empleo,
                          "empleo": empleo, "capital_humano": h, "participacion_trabajo": 1 - alfa, "ptf": ptf})
    return pd.DataFrame(filas)


def test_contabilidad_recupera_cada_fuente_del_crecimiento():
    paises = {"COL": (0.5, 2.0, 1.0), "AAA": (-0.3, 3.0, 0.5)}
    p = _economia_cobb_douglas(paises)
    out = contabilidad(p, {"Colombia": {"COL"}, "Otro": {"AAA"}})
    for periodo in ("1995-2023", "2010-2023"):
        for grupo, iso3 in (("Colombia", "COL"), ("Otro", "AAA")):
            ga, gk, gh = paises[iso3]
            r = out[periodo][grupo]
            assert r["n"] == 1
            assert r["capital"] == pytest.approx(0.4 * gk)
            assert r["capital_humano"] == pytest.approx(0.6 * gh)
            assert r["productividad"] == pytest.approx(ga)
            assert r["producto_por_trabajador"] == pytest.approx(ga + 0.4 * gk + 0.6 * gh)


def test_contabilidad_las_partes_suman_el_total_y_excluye_paises_incompletos():
    p = _economia_cobb_douglas({"COL": (0.5, 2.0, 1.0), "AAA": (1.0, 1.0, 1.0), "BBB": (0.0, 2.0, 0.0)})
    p = p[~((p.iso3 == "BBB") & (p.anio == 2023))]  # BBB no tiene el año final: no puede entrar
    r = contabilidad(p, {"Todos": {"COL", "AAA", "BBB"}}, periodos=((1995, 2023),))["1995-2023"]["Todos"]
    assert r["n"] == 2
    # con dos países la mediana es el promedio, y el promedio de sumas es la suma de promedios
    assert r["capital"] + r["capital_humano"] + r["productividad"] == pytest.approx(r["producto_por_trabajador"])


def test_trayectoria_vale_100_en_el_anio_base_y_sigue_al_ingreso():
    anios = range(1995, 2006)
    p = pd.DataFrame([{"iso3": iso3, "anio": a, "pib_pc_ppa": base * f ** (a - 2000)}
                      for iso3, base, f in (("COL", 5000.0, 1.05), ("AAA", 20000.0, 1.05), ("BBB", 800.0, 1.0),
                                            ("CCC", 3000.0, 1.02), ("DDD", 9000.0, 1.30))
                      for a in anios])
    p = p[~((p.iso3 == "BBB") & (p.anio == 2000))]  # sin año base no se puede indexar: queda fuera
    out = trayectoria(p, {"Colombia": {"COL"}, "Ricos": {"AAA"}, "Sin base": {"BBB"}, "Tres": {"AAA", "CCC", "DDD"}})
    assert out["Colombia"][2000] == pytest.approx(100)
    assert out["Colombia"][2005] == pytest.approx(100 * 1.05 ** 5)
    # el índice no depende del nivel: dos países que crecen igual tienen la misma trayectoria
    assert out["Ricos"] == pytest.approx(out["Colombia"])
    assert out["Sin base"] == {}
    # el grupo usa la mediana: DDD, que crece 30 % al año, no arrastra la trayectoria
    assert out["Tres"][2005] == pytest.approx(100 * 1.05 ** 5)


def test_por_periodo_usa_la_mediana_entre_paises():
    p = pd.DataFrame([{"iso3": iso3, "anio": a, "crec_pib_pc": g}
                      for iso3, g in (("A", 1.0), ("B", 2.0), ("C", 30.0)) for a in range(2000, 2026)])
    out = por_periodo(p, {"G": {"A", "B", "C"}})
    # un caso extremo (C, 30 %) no arrastra el resultado del grupo
    assert out["G"] == {"2000-2009": 2.0, "2010-2019": 2.0, "2020-2025": 2.0, "2000-2025": 2.0}


def _corte_transversal(beta, n=120, semilla=7):
    rng = np.random.default_rng(semilla)
    filas = []
    for i in range(n):
        iso3 = "COL" if i == 0 else f"P{i:03d}"
        log_ini = rng.uniform(7, 11)
        inversion, instituciones, crec_pob = rng.normal(22, 4), rng.normal(0, 1), rng.normal(1.5, 0.8)
        crec = 2 + beta * (log_ini - 9) + 0.05 * (inversion - 22) + 0.3 * instituciones + rng.normal(0, 0.3)
        fin = np.exp(log_ini + crec / 100 * 24)
        for anio, ing in ((2000, np.exp(log_ini)), (2024, fin)):
            filas.append({"iso3": iso3, "anio": anio, "pib_pc_ppa": ing, "inversion_pib": inversion,
                          "efectividad_gobierno": instituciones, "crec_poblacion": crec_pob})
    return pd.DataFrame(filas)


def test_convergencia_detecta_la_que_existe_y_no_inventa_la_que_no():
    con = convergencia(_corte_transversal(beta=-0.8))
    assert con["n"] == 120
    assert con["coef"]["log_ini"] == pytest.approx(-0.8, abs=0.1)
    assert con["p"]["log_ini"] < 0.001
    sin = convergencia(_corte_transversal(beta=0.0))
    assert abs(sin["coef"]["log_ini"]) < 0.1
    assert sin["p"]["log_ini"] > 0.01


def test_convergencia_el_residuo_de_colombia_es_observado_menos_predicho():
    c = convergencia(_corte_transversal(beta=-0.8))["colombia"]
    assert c["residuo"] == pytest.approx(c["observado"] - c["predicho"])
    assert 0 <= c["percentil_residuo"] <= 1


def test_grupos_separa_a_colombia_de_la_region():
    p = pd.DataFrame({"iso3": ["COL", "PER", "CHL", "ZAF"], "latinoamerica": [1, 1, 1, 0]})
    g = grupos(p, ["PER", "ZAF"])
    assert g["Latinoamérica"] == {"PER", "CHL"}
    assert g["Gemelos"] == {"PER", "ZAF"}
    assert g["Mundo"] == {"COL", "PER", "CHL", "ZAF"}
