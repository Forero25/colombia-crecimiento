"""Las cifras de «Lo que encontré» en el README salen de resultados/*.json.

El README dice que sus cifras «cambian cuando el Banco Mundial actualiza sus series»; esta prueba hace que, si el
pipeline mueve una y el README no se actualiza, el cambio no pase en silencio. Cada número se compara al redondeo con
que el README lo muestra (formato colombiano: coma decimal y signo menos tipográfico).
"""
import json
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
README = (RAIZ / "README.md").read_text(encoding="utf-8")
R = {n: json.loads((RAIZ / "resultados" / f"{n}.json").read_text(encoding="utf-8"))
     for n in ("gemelos", "crecimiento", "emprendimiento", "pronostico")}

NOMBRES = {"PER": "Perú", "RUS": "Rusia", "ECU": "Ecuador", "BRA": "Brasil", "BOL": "Bolivia", "ARM": "Armenia",
           "JAM": "Jamaica", "KAZ": "Kazajistán", "MEX": "México", "CHL": "Chile", "ARG": "Argentina", "ZAF": "Sudáfrica"}


def numero(texto: str) -> float:
    return float(texto.replace("−", "-").replace("+", "").replace(".", "").replace(",", "."))


def buscar(patron: str) -> list[float]:
    m = re.search(patron, README)
    assert m, f"el README no tiene el texto esperado: {patron}"
    return [numero(g) for g in m.groups()]


N = r"([−+]?\d[\d.]*(?:,\d+)?)"  # un número del README, con signo opcional


def test_gemelos():
    g = R["gemelos"]
    paises, umbral = buscar(rf"doce rasgos de 2015-2024 para {N} países, los gemelos estables de Colombia \(entre los diez más cercanos en al menos el {N} %")
    assert [paises, umbral] == [g["reciente"]["n_paises"], 100 * g["umbral_estable"]]
    m = re.search(r"\) son ([^:]+): economías", README)
    assert m, "no encontré la lista de gemelos estables"
    nombres = re.split(r", | y ", m.group(1))
    faltan = [c for c in g["gemelos_estables"] if c not in NOMBRES]
    assert not faltan, f"agregar el nombre en español de {faltan} a NOMBRES"
    assert nombres == [NOMBRES[c] for c in g["gemelos_estables"]]


def test_crecimiento_y_convergencia():
    p = R["crecimiento"]["por_periodo"]
    col, latam, gem = buscar(rf"creció {N} % al año entre 2000 y 2025, más que la mediana de América Latina \({N} %\) y un poco menos que sus gemelos \({N} %\)")
    assert [col, latam, gem] == [round(p[k]["2000-2025"], 1) for k in ("Colombia", "Latinoamérica", "Gemelos")]
    assert p["Latinoamérica"]["2000-2025"] < p["Colombia"]["2000-2025"] < p["Gemelos"]["2000-2025"]
    residuo, n = buscar(rf"creció {N} puntos por año más de lo que predice una regresión de convergencia entre {N} países")
    c = R["crecimiento"]["convergencia"]
    assert [residuo, n] == [round(c["colombia"]["residuo"], 2), c["n"]]


def test_contabilidad():
    largo = R["crecimiento"]["contabilidad"]["1995-2023"]["Colombia"]
    ptf, capital, humano = buscar(rf"entre 1995 y 2023 la productividad total de los factores restó {N} puntos por año al producto por trabajador; el crecimiento vino del capital \({N}\) y del capital humano \({N}\)")
    assert [-ptf, capital, humano] == [round(largo[k], 2) for k in ("productividad", "capital", "capital_humano")]
    (reciente,) = buscar(rf"Entre 2010 y 2023 la productividad ya sumó {N}")
    assert reciente == round(R["crecimiento"]["contabilidad"]["2010-2023"]["Colombia"]["productividad"], 2)


def test_empresas_nuevas():
    e = R["emprendimiento"]
    densidad, exceso, github = buscar(rf"Colombia registra {N} empresas nuevas por cada 1.000 adultos \(2015-2022\), {N} % más de lo esperado para su ingreso, y {N} desarrolladores")
    assert densidad == round(e["densidad"]["colombia"], 2)
    assert exceso == round(100 * (e["densidad"]["razon_colombia"] - 1))
    assert github == round(e["github"]["colombia"], 1)
    paises, coef, p = buscar(rf"en un panel de {N} países con efectos fijos de país y año, crear más empresas no anticipa crecer más \(coeficiente {N}, valor p {N}\)")
    d = e["panel"]["densidad_a_crecimiento"]
    assert [paises, coef, p] == [d["paises"], round(d["coef"], 3), round(d["p"], 2)]


def test_pronostico():
    h1 = R["pronostico"]["evaluacion"]["h1"]
    mae = h1["mae"]
    (mejora,) = buscar(rf"el gradient boosting reduce {N} % el error del modelo ingenuo a un año")
    assert mejora == round(100 * (1 - mae["boosting"] / mae["ingenuo"]))
    assert "quitarle las variables de emprendimiento no lo empeora" in README
    assert mae["boosting_sin_emprendimiento"] <= mae["boosting"]
    media, bajo, alto, cobertura = buscar(rf"Para 2026 pronostica {N} % de crecimiento del PIB por persona, con un intervalo del 80 % de {N} % a {N} % que en la evaluación contuvo el valor real el {N} %")
    f = R["pronostico"]["pronostico"]["h1"]
    assert [media, bajo, alto] == [round(f[k], 1) for k in ("media", "bajo", "alto")]
    assert cobertura == round(100 * h1["cobertura_intervalo_80"])
