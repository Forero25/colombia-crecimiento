"""Penn World Table 11.0 (Feenstra, Inklaar y Timmer; CC BY 4.0), desde DataverseNL.
Se guardan las columnas que usa la descomposición del crecimiento.

La descarga reintenta con espera creciente y el archivo se revisa antes de guardarlo: tiene que ser un .dta legible,
traer las columnas que usa el análisis y a Colombia. Antes un corte de red pasajero hacia DataverseNL («Network is
unreachable», 18-dic-2026) tumbaba todo el pipeline sin reintentar, y un archivo distinto (una página de error, otra
versión de la tabla) solo fallaba más adelante, en la carga a PostgreSQL o en dbt.
"""
import io, os, sys, time, urllib.request
import pandas as pd

URL = "https://dataverse.nl/api/access/datafile/554030"   # pwt110.dta
COLS = ["countrycode", "country", "year", "rgdpna", "rkna", "emp", "avh", "hc", "labsh", "rtfpna", "pop", "rgdpo", "ctfp"]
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


def leer(contenido: bytes) -> pd.DataFrame:
    """Tabla con las columnas de COLS si el .dta tiene la forma esperada; si no, detiene la ingesta con el motivo."""
    try:
        df = pd.read_stata(io.BytesIO(contenido))
    except Exception as e:  # noqa: BLE001
        raise SystemExit(f"PWT: el archivo no es un .dta legible ({type(e).__name__}: {e})")
    faltan = [c for c in COLS if c not in df]
    if faltan:
        raise SystemExit(f"PWT: faltan las columnas {faltan}")
    if not (df["countrycode"] == "COL").any():
        raise SystemExit("PWT: no trae a Colombia (countrycode COL)")
    return df[COLS]


def main(destino="data/raw", pedir=pedir):
    os.makedirs(destino, exist_ok=True)
    df = leer(pedir())
    df.to_csv(f"{destino}/pwt110.csv", index=False)
    print("pwt", df.shape, df.year.min(), df.year.max())


if __name__ == "__main__":
    main()
