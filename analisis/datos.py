"""Lectura de los marts de PostgreSQL y utilidades comunes."""
import json, os
import numpy as np
import pandas as pd
import psycopg

RES, PUB = "resultados", "publicado"
SEMILLA = 2026


def con():
    return psycopg.connect(host=os.environ.get("PGHOST", "localhost"), port=os.environ.get("PGPORT", "5432"),
                           user=os.environ.get("PGUSER", "postgres"), password=os.environ.get("PGPASSWORD", ""),
                           dbname=os.environ.get("PGDATABASE", "crecimiento"))


def leer(sql):
    with con() as c, c.cursor() as cur:
        cur.execute(sql)
        cols = [d.name for d in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=cols)


def panel():
    df = leer("SELECT * FROM marts.panel_analisis ORDER BY iso3, anio")
    for c in df.columns:
        if c not in ("iso3", "pais", "region", "ingreso", "latinoamerica"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def _limpio(o, d=9):
    if isinstance(o, float):
        return None if o != o else round(o, d)
    if isinstance(o, (np.floating,)):
        return None if o != o else round(float(o), d)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, dict):
        return {str(k): _limpio(v, d) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_limpio(v, d) for v in o]
    return o


def guardar(nombre, obj, res=RES):
    """Escribe resultados/<nombre>.json en UTF-8 y de forma atómica.

    _limpio convierte NaN en null, pero un infinito pasa y allow_nan=False lo rechaza a mitad del volcado: antes eso
    dejaba el JSON publicado truncado. Ahora se escribe a un .parcial que solo reemplaza al anterior si salió completo.
    """
    os.makedirs(res, exist_ok=True)
    destino, parcial = f"{res}/{nombre}.json", f"{res}/{nombre}.json.parcial"
    try:
        with open(parcial, "w", encoding="utf-8") as f:
            json.dump(_limpio(obj), f, ensure_ascii=False, indent=1, allow_nan=False)
        os.replace(parcial, destino)
    finally:
        if os.path.exists(parcial):
            os.remove(parcial)
