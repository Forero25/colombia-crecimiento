"""Informe de las filas que rompen las pruebas de dbt (ingesta/fallas_dbt.py), con un cursor simulado y sin base."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingesta"))
import fallas_dbt  # noqa: E402


class CursorFalso:
    """Responde a las consultas de fallas() con tablas en memoria: {nombre: (columnas, filas)}."""

    def __init__(self, tablas):
        self.tablas = tablas
        self._res, self.description = [], []

    def execute(self, sql, params=None):
        if "information_schema" in sql:
            self._res = [(t,) for t in sorted(self.tablas)]
            return
        tabla = sql.split('"auditoria".')[1].split('"')[1]
        cols, filas = self.tablas[tabla]
        if "count(*)" in sql:
            self._res = [(len(filas),)]
        elif "limit 0" in sql:
            self.description = [SimpleNamespace(name=c) for c in cols]
            self._res = []
        else:
            pedidas = [c.strip('"') for c in sql.split("select ")[1].split(" from")[0].split(", ")]
            idx = [cols.index(c) for c in pedidas]
            self._res = sorted(tuple(f[i] for i in idx) for f in filas)[:fallas_dbt.MAX_FILAS]

    def fetchone(self):
        return self._res[0]

    def fetchall(self):
        return self._res


def test_muestra_solo_las_pruebas_con_filas_y_el_valor_primero():
    cur = CursorFalso({
        "entre_panel_inversion": (["valor_fuera_de_rango", "anio", "iso3", "pib", "pais"],
                                  [(91.2, 2015, "AAA", 1.0, "Aaa"), (-25.0, 2021, "BBB", 2.0, "Bbb")]),
        "unique_paises_iso3": (["iso3", "n"], []),
    })
    res = fallas_dbt.fallas(cur)
    assert list(res) == ["entre_panel_inversion"]
    cols, filas, n = res["entre_panel_inversion"]
    assert cols == ["valor_fuera_de_rango", "iso3", "pais", "anio"]  # columnas que sirven, en ese orden
    assert n == 2 and filas[0] == (-25.0, "BBB", "Bbb", 2021)


def test_una_prueba_sin_columnas_conocidas_muestra_todas():
    cur = CursorFalso({"latam": (["?column?"], [(1,)])})
    cols, filas, n = fallas_dbt.fallas(cur)["latam"]
    assert cols == ["?column?"] and filas == [(1,)] and n == 1
