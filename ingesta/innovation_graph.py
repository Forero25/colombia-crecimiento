"""GitHub Innovation Graph (CC0): desarrolladores, repositorios, pushes y organizaciones por economía y trimestre.
Fuente: https://github.com/github/innovationgraph

Cada archivo se revisa antes de guardarlo: encabezado con la métrica, iso2_code, year y quarter (las columnas que
lee ingesta/cargar.py), al menos una fila y valores numéricos. Antes se guardaba lo que llegara: una respuesta vacía,
una página de error o un cambio de columnas terminaba en data/raw y en el release «crudos», y el pipeline solo fallaba
después, en la carga a PostgreSQL o en dbt. Además, un corte de red pasajero tumbaba toda la corrida sin reintentar.
"""
import csv, io, os, sys, time, urllib.request

BASE = "https://raw.githubusercontent.com/github/innovationgraph/main/data/"
ARCHIVOS = ["developers.csv", "repositories.csv", "git_pushes.csv", "organizations.csv"]
UA = {"User-Agent": "colombia-crecimiento portfolio project (github.com/Forero25/colombia-crecimiento)"}


def pedir(url, intentos=4, espera=5):
    """Bytes de la URL; reintenta con espera creciente y se detiene con un mensaje si nunca responde."""
    for i in range(intentos):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            print("reintento", url, e, file=sys.stderr)
            if i < intentos - 1:
                time.sleep(espera * (i + 1))
    raise SystemExit(f"No se pudo leer {url}")


def validar(nombre, contenido):
    """Número de filas de datos si el CSV tiene la forma esperada; si no, detiene la ingesta con el motivo."""
    metrica = nombre.removesuffix(".csv")
    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise SystemExit(f"{nombre}: no es texto UTF-8")
    filas = list(csv.reader(io.StringIO(texto)))
    if not filas:
        raise SystemExit(f"{nombre}: llegó vacío")
    encabezado = [c.strip() for c in filas[0]]
    faltan = [c for c in (metrica, "iso2_code", "year", "quarter") if c not in encabezado]
    if faltan:
        raise SystemExit(f"{nombre}: faltan las columnas {faltan} (encabezado: {encabezado[:6]})")
    datos = [f for f in filas[1:] if any(c.strip() for c in f)]
    if not datos:
        raise SystemExit(f"{nombre}: tiene encabezado pero ninguna fila")
    idx = {c: encabezado.index(c) for c in (metrica, "year", "quarter")}
    for n, f in enumerate(datos, start=2):
        try:
            for c, i in idx.items():
                int(f[i])
        except (ValueError, IndexError):
            raise SystemExit(f"{nombre}, línea {n}: valor no numérico en {c}: {f}")
    return len(datos)


def main(destino="data/raw/innovation_graph", pedir=pedir):
    os.makedirs(destino, exist_ok=True)
    for a in ARCHIVOS:
        contenido = pedir(BASE + a)
        n = validar(a, contenido)
        # se escribe en un temporal y se renombra: si algo falla, no queda un archivo a medias en data/raw
        tmp = f"{destino}/{a}.tmp"
        with open(tmp, "wb") as f:
            f.write(contenido)
        os.replace(tmp, f"{destino}/{a}")
        print(a, n, "filas")


if __name__ == "__main__":
    main()
