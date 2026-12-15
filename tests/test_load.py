"""Tests de la carga a la base, usando SQLite en lugar de Redshift (no necesita red ni claves)."""

from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, create_engine, text

from air_quality.load import create_tables, load_day

# En SQLite el schema por defecto se llama "main"; reemplaza al schema de Redshift.
SCHEMA = "main"


def make_engine(tmp_path: Path) -> Engine:
    """Crea una base SQLite vacía en un archivo temporal, con las tablas raw_."""
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_tables(engine, SCHEMA)
    return engine


def make_measurements(day: date) -> pd.DataFrame:
    """Arma un DataFrame de mediciones igual al de silver, con 2 filas."""
    return pd.DataFrame(
        {
            "day": [day, day],
            "station_id": ["43123005", "43123005"],
            "pollutant": ["NO", "NO"],
            "pollutant_code": ["7", "7"],
            "unit": ["µg/m3", "µg/m3"],
            "hour": [1, 2],
            "value": [25.0, 23.0],
        }
    )


def count_rows(engine: Engine) -> int:
    """Cuenta las filas de raw_measurements."""
    with engine.connect() as conn:
        return conn.execute(text("SELECT COUNT(*) FROM raw_measurements")).scalar_one()


def test_load_same_day_twice_does_not_duplicate(tmp_path: Path) -> None:
    engine = make_engine(tmp_path)
    day = date(2026, 11, 20)
    load_day(engine, make_measurements(day), "raw_measurements", day, SCHEMA)
    load_day(engine, make_measurements(day), "raw_measurements", day, SCHEMA)
    assert count_rows(engine) == 2


def test_load_other_day_keeps_previous(tmp_path: Path) -> None:
    engine = make_engine(tmp_path)
    first, second = date(2026, 11, 20), date(2026, 11, 21)
    load_day(engine, make_measurements(first), "raw_measurements", first, SCHEMA)
    load_day(engine, make_measurements(second), "raw_measurements", second, SCHEMA)
    assert count_rows(engine) == 4


def test_create_tables_twice_is_safe(tmp_path: Path) -> None:
    engine = make_engine(tmp_path)
    create_tables(engine, SCHEMA)  # segunda vez: no debe fallar
