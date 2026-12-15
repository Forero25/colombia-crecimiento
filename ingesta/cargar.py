"""Carga los CSV crudos al esquema raw de PostgreSQL (COPY). Lee la conexión de variables de entorno."""
import csv, glob, os
import psycopg

TABLAS = {
    "raw.paises": ("data/raw/paises.csv", "iso3 text, iso2 text, pais text, region text, ingreso text, lat text, lon text"),
    "raw.banco_mundial": ("data/raw/banco_mundial.csv", "iso3 text, indicador text, anio int, valor double precision"),
    "raw.indicadores": ("data/raw/indicadores.csv", "indicador text, fuente text, descripcion text"),
    "raw.gh_developers": ("data/raw/innovation_graph/developers.csv", "developers bigint, iso2_code text, year int, quarter int"),
    "raw.gh_repositories": ("data/raw/innovation_graph/repositories.csv", "repositories bigint, iso2_code text, year int, quarter int"),
    "raw.gh_git_pushes": ("data/raw/innovation_graph/git_pushes.csv", "git_pushes bigint, iso2_code text, year int, quarter int"),
    "raw.rues_mensual": ("data/raw/rues/mensual_camara.csv", "ym text, camara_comercio text, categoria_matricula text, organizacion_juridica text, n bigint"),
    "raw.rues_sector": ("data/raw/rues/anual_sector.csv", "anio text, categoria_matricula text, ciiu2 text, n bigint"),
    "raw.pwt": ("data/raw/pwt110.csv", "countrycode text, country text, year int, rgdpna double precision, rkna double precision, emp double precision, avh double precision, hc double precision, labsh double precision, rtfpna double precision, pop double precision, rgdpo double precision, ctfp double precision"),
    "raw.gh_organizations": ("data/raw/innovation_graph/organizations.csv", "organizations bigint, iso2_code text, year int, quarter int"),
}


def filas(ruta: str, nombres: list[str]):
    """Filas del CSV en el orden de `nombres`, buscadas por encabezado y no por posición.

    Antes se tomaban las primeras columnas en orden: si una fuente cambiaba el orden o faltaba una columna (pwt.py
    guarda solo las que trae el archivo de la PWT), los valores se corrían a la columna vecina sin ningún error."""
    with open(ruta, newline="", encoding="utf-8") as f:
        r = csv.reader(f)
        encabezado = next(r)
        faltan = [n for n in nombres if n not in encabezado]
        if faltan:
            raise SystemExit(f"{ruta}: faltan las columnas {faltan}")
        idx = [encabezado.index(n) for n in nombres]
        for fila in r:
            yield [None if fila[i] == "" else fila[i] for i in idx]


def conexion():
    return psycopg.connect(host=os.environ.get("PGHOST", "localhost"), port=os.environ.get("PGPORT", "5432"),
                           user=os.environ.get("PGUSER", "postgres"), password=os.environ.get("PGPASSWORD", ""),
                           dbname=os.environ.get("PGDATABASE", "crecimiento"))


def main():
    with conexion() as con, con.cursor() as cur:
        cur.execute("CREATE SCHEMA IF NOT EXISTS raw")
        for tabla, (ruta, cols) in TABLAS.items():
            if not os.path.exists(ruta):
                print("falta", ruta)
                continue
            cur.execute(f"DROP TABLE IF EXISTS {tabla} CASCADE; CREATE TABLE {tabla} ({cols})")
            nombres = [c.split()[0] for c in cols.split(", ")]
            with cur.copy(f"COPY {tabla} ({', '.join(nombres)}) FROM STDIN") as cp:
                for fila in filas(ruta, nombres):
                    cp.write_row(fila)
            cur.execute(f"SELECT count(*) FROM {tabla}")
            print(tabla, cur.fetchone()[0])


if __name__ == "__main__":
    main()
