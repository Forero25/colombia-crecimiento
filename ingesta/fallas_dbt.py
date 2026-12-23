"""Imprime las filas que rompieron las pruebas de dbt (guardadas en el esquema auditoria).

dbt solo dice cuántas filas fallaron. Cuando el pipeline corre en GitHub Actions la base desaparece al terminar,
así que sin esto no hay forma de saber qué país y año cayó fuera de rango."""
import os
import sys

import psycopg

COLUMNAS_PRIMERO = ["valor_fuera_de_rango", "iso3", "pais", "anio"]
MAX_FILAS = 30


def conexion():
    return psycopg.connect(host=os.environ.get("PGHOST", "localhost"), port=os.environ.get("PGPORT", "5432"),
                           user=os.environ.get("PGUSER", "postgres"), password=os.environ.get("PGPASSWORD", ""),
                           dbname=os.environ.get("PGDATABASE", "crecimiento"))


def fallas(cur, esquema: str = "auditoria") -> dict[str, tuple[list[str], list[tuple], int]]:
    """Por cada prueba con filas: columnas a mostrar, primeras filas y total."""
    cur.execute("select table_name from information_schema.tables where table_schema = %s order by table_name",
                (esquema,))
    salida = {}
    for (tabla,) in cur.fetchall():
        cur.execute(f'select count(*) from "{esquema}"."{tabla}"')
        n = cur.fetchone()[0]
        if not n:
            continue
        cur.execute(f'select * from "{esquema}"."{tabla}" limit 0')
        todas = [d.name for d in cur.description]
        cols = [c for c in COLUMNAS_PRIMERO if c in todas] or todas
        lista = ", ".join(f'"{c}"' for c in cols)
        cur.execute(f'select {lista} from "{esquema}"."{tabla}" order by 1 limit {MAX_FILAS}')
        salida[tabla] = (cols, cur.fetchall(), n)
    return salida


def main() -> int:
    with conexion() as con, con.cursor() as cur:
        res = fallas(cur)
    if not res:
        print("No hay filas guardadas de pruebas fallidas.")
    for tabla, (cols, filas, n) in res.items():
        print(f"\n{tabla}: {n} filas" + (f" (se muestran {MAX_FILAS})" if n > MAX_FILAS else ""))
        print("  " + " | ".join(cols))
        for f in filas:
            print("  " + " | ".join("" if v is None else str(v) for v in f))
    return 0


if __name__ == "__main__":
    sys.exit(main())
