"""Penn World Table 11.0 (Feenstra, Inklaar y Timmer; CC BY 4.0), desde DataverseNL.
Se guardan las columnas que usa la descomposición del crecimiento.

La descarga reintenta con espera creciente y el archivo se revisa antes de guardarlo: tiene que ser un .dta legible,
traer las columnas que usa el análisis y a Colombia. Antes un corte de red pasajero hacia DataverseNL («Network is
unreachable», 18-dic-2026) tumbaba todo el pipeline sin reintentar, y un archivo distinto (una página de error, otra
versión de la tabla) solo fallaba más adelante, en la carga a PostgreSQL o en dbt.

Si DataverseNL no responde en ningún intento, se usa la copia de pwt110.csv que guarda el release «crudos» de este
repositorio, revisada con las mismas reglas. La PWT 11.0 es una versión cerrada (no se revisa), así que la copia trae
los mismos datos; la licencia CC BY 4.0 permite redistribuirla citando la fuente. El 23 y el 24-dic-2026 DataverseNL no
contestó («Connection timed out» en los 5 intentos) y el Pipeline se cayó sin llegar a dbt ni al análisis.
"""
import io, os, sys, time, urllib.request, zipfile
import pandas as pd

URL = "https://dataverse.nl/api/access/datafile/554030"   # pwt110.dta
COLS = ["countrycode", "country", "year", "rgdpna", "rkna", "emp", "avh", "hc", "labsh", "rtfpna", "pop", "rgdpo", "ctfp"]
RESPALDO = "https://github.com/Forero25/colombia-crecimiento/releases/download/crudos/crudos.zip"
RUTA_RESPALDO = "raw/pwt110.csv"   # dentro de crudos.zip
UA = {"User-Agent": "colombia-crecimiento portfolio project (github.com/Forero25/colombia-crecimiento)"}


def pedir(url=URL, intentos=5, espera=15):
    """Bytes de la URL; reintenta con espera creciente y se detiene con un mensaje si nunca responde."""
    for i in range(intentos):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            print(f"reintento {i + 1} de {intentos}", url, e, file=sys.stderr)
            if i < intentos - 1:
                time.sleep(espera * (i + 1))
    raise SystemExit(f"No se pudo leer {url}")


def validar(df: pd.DataFrame) -> pd.DataFrame:
    """Las columnas de COLS si la tabla trae todas y a Colombia; si no, detiene la ingesta con el motivo."""
    faltan = [c for c in COLS if c not in df]
    if faltan:
        raise SystemExit(f"PWT: faltan las columnas {faltan}")
    if not (df["countrycode"] == "COL").any():
        raise SystemExit("PWT: no trae a Colombia (countrycode COL)")
    return df[COLS]


def leer(contenido: bytes) -> pd.DataFrame:
    """Tabla con las columnas de COLS si el .dta tiene la forma esperada; si no, detiene la ingesta con el motivo."""
    try:
        df = pd.read_stata(io.BytesIO(contenido))
    except Exception as e:  # noqa: BLE001
        raise SystemExit(f"PWT: el archivo no es un .dta legible ({type(e).__name__}: {e})")
    return validar(df)


def leer_respaldo(contenido: bytes) -> pd.DataFrame:
    """Tabla de pwt110.csv dentro de crudos.zip, con las mismas revisiones que el .dta de DataverseNL."""
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as z, z.open(RUTA_RESPALDO) as f:
            df = pd.read_csv(f, encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        raise SystemExit(f"PWT: la copia del release no trae un {RUTA_RESPALDO} legible ({type(e).__name__}: {e})")
    return validar(df)


def main(destino="data/raw", pedir=pedir, respaldo=lambda: pedir_respaldo()):
    os.makedirs(destino, exist_ok=True)
    try:
        contenido = pedir()
    except SystemExit as e:
        print(f"PWT: {e}. Se usa la copia del release «crudos» ({RESPALDO}).", file=sys.stderr)
        df = leer_respaldo(respaldo())
    else:
        df = leer(contenido)
    df.to_csv(f"{destino}/pwt110.csv", index=False)
    print("pwt", df.shape, df.year.min(), df.year.max())


def pedir_respaldo():
    """Bytes de crudos.zip del release, con reintentos como la descarga principal."""
    return pedir(RESPALDO, intentos=3)


if __name__ == "__main__":
    main()
