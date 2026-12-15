"""Carga silver -> Redshift: sube las tablas Parquet de un día a las tablas raw_."""

import argparse
import logging
import os
from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, text

from air_quality.db import get_engine, get_schema

logger = logging.getLogger(__name__)

# Estructura de cada tabla en Redshift: nombre de columna -> tipo SQL.
# Los nombres coinciden con las columnas de silver, así pandas inserta sin traducir nada.
TABLES = {
    "raw_stations": {
        "day": "DATE",
        "station_id": "VARCHAR(16)",
        "station_name": "VARCHAR(256)",
        "station_type": "VARCHAR(32)",
        "area_type": "VARCHAR(32)",
        "municipality_id": "VARCHAR(16)",
        "municipality": "VARCHAR(256)",
        "county_id": "VARCHAR(8)",
        "county": "VARCHAR(256)",
        "altitude": "DOUBLE PRECISION",
        "latitude": "DOUBLE PRECISION",
        "longitude": "DOUBLE PRECISION",
    },
    "raw_measurements": {
        "day": "DATE",
        "station_id": "VARCHAR(16)",
        "pollutant": "VARCHAR(16)",
        "pollutant_code": "VARCHAR(8)",
        "unit": "VARCHAR(16)",  # en Redshift el largo es en bytes: "µ" ocupa 2
        "hour": "SMALLINT",
        "value": "DOUBLE PRECISION",
    },
}

# De qué carpeta de silver sale cada tabla de Redshift.
SILVER_SOURCE = {"raw_stations": "stations", "raw_measurements": "measurements"}


def create_tables(engine: Engine, schema: str) -> None:
    """Crea las tablas raw_ si todavía no existen (si ya existen, no hace nada)."""
    with engine.begin() as conn:
        for table, columns in TABLES.items():
            cols = ", ".join(f"{name} {sql_type}" for name, sql_type in columns.items())
            conn.execute(text(f'CREATE TABLE IF NOT EXISTS "{schema}".{table} ({cols})'))


def load_day(engine: Engine, df: pd.DataFrame, table: str, day: date, schema: str) -> None:
    """Reemplaza los datos de un día: borra lo que había de esa fecha e inserta el DataFrame.

    Las dos cosas van en una misma transacción: si el INSERT falla, el DELETE se deshace.
    """
    with engine.begin() as conn:
        delete = text(f'DELETE FROM "{schema}".{table} WHERE day = :day')
        conn.execute(delete, {"day": day.isoformat()})  # la fecha como texto 'YYYY-MM-DD'
        df.to_sql(
            table,
            conn,
            schema=schema,
            if_exists="append",  # la tabla ya existe: solo agregar filas
            index=False,
            method="multi",  # varias filas por INSERT, mucho más rápido en Redshift
            chunksize=1000,  # de a 1000 filas por INSERT
        )


def run_day(day: date, base_dir: Path) -> None:
    """Lee las tablas de silver de una fecha y las carga en Redshift."""
    engine = get_engine()
    schema = get_schema()
    create_tables(engine, schema)
    for table, folder in SILVER_SOURCE.items():
        path = base_dir / "silver" / folder / f"fecha={day.isoformat()}" / "data.parquet"
        df = pd.read_parquet(path)
        load_day(engine, df, table, day, schema)
        logger.info("%s: %d filas cargadas para %s", table, len(df), day)


def main() -> None:
    """Punto de entrada del comando air-quality-load."""
    parser = argparse.ArgumentParser(description="Carga silver (Parquet) a Redshift")
    parser.add_argument("--fecha", type=date.fromisoformat, required=True, help="YYYY-MM-DD")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_day(args.fecha, Path(os.getenv("DATA_DIR", "data")))


if __name__ == "__main__":
    main()
