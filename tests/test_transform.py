"""Tests de la transformación bronze -> silver, usando una muestra real de la API."""

import json
from datetime import date
from pathlib import Path

import pandas as pd

from air_quality.transform import (
    drop_incomplete_rows,
    parse_coordinates,
    parse_number,
    save_silver,
    to_measurements,
    to_stations,
)

DAY = date(2026, 12, 1)
# 3 filas reales del 1/12/2026: Reus NO (24 horas), L'Hospitalet PM10 (le faltan 3 horas)
# y Reus CO (no trae ninguna hora). Reus aparece dos veces.
SAMPLE = json.loads(
    (Path(__file__).parent / "fixtures" / "air_quality_sample.json").read_text(encoding="utf-8")
)


def test_parse_coordinates_uses_geocoded_column() -> None:
    record = {
        "latitud": "4142611",
        "longitud": "21480017",
        "geocoded_column": {"type": "Point", "coordinates": [2.1480017, 41.42611]},
    }
    assert parse_coordinates(record) == (41.42611, 2.1480017)


def test_parse_coordinates_without_geocoded_column() -> None:
    record = {"latitud": "41.150803", "longitud": "1.1202013"}
    assert parse_coordinates(record) == (41.150803, 1.1202013)


def test_parse_number() -> None:
    assert parse_number("41.150803") == 41.150803
    assert parse_number("1,5") == 1.5
    assert parse_number("") is None


def test_to_measurements_one_row_per_hour_with_data() -> None:
    measurements = to_measurements(SAMPLE, DAY)
    # PM10 no trae h10, h11 ni h12; CO no trae ninguna hora.
    assert len(measurements) == 24 + 21 + 0
    row = measurements[(measurements["station_id"] == "43123005") & (measurements["hour"] == 8)]
    assert row[row["pollutant"] == "NO"]["value"].iloc[0] == 82


def test_to_measurements_normalizes_units() -> None:
    units = set(to_measurements(SAMPLE, DAY)["unit"])
    assert units == {"µg/m3"}


def test_to_measurements_drops_duplicated_rows() -> None:
    # La API puede repetir la misma fila (decisión 015): no tiene que duplicar mediciones.
    reus_no = next(r for r in SAMPLE if r["codi_eoi"] == "43123005" and r["contaminant"] == "NO")
    measurements = to_measurements([reus_no, dict(reus_no)], DAY)
    assert len(measurements) == 24


def test_to_measurements_drops_conflicting_hours() -> None:
    # Decisión 018: si dos copias difieren en una hora, esa hora se descarta;
    # si solo una trae dato, se usa ese.
    base = {"codi_eoi": "08019060", "contaminant": "NO2", "magnitud": "8", "unitats": "ug/m3"}
    first = {**base, "h01": "30", "h02": "40"}
    second = {**base, "h01": "30", "h02": "45", "h03": "50"}
    measurements = to_measurements([first, second], DAY)
    assert sorted(measurements["hour"]) == [1, 3]


def test_drop_incomplete_rows() -> None:
    # Caso real del 23/3/2026: fila sin contaminant, nombre ni unidad, coordenadas en 0
    broken = {"codi_eoi": "08019806", "magnitud": "10", "latitud": "0", "h01": "20"}
    assert drop_incomplete_rows([*SAMPLE, broken]) == SAMPLE


def test_to_stations_one_row_per_station() -> None:
    stations = to_stations(SAMPLE, DAY)
    assert len(stations) == 2  # Reus viene dos veces en la API
    reus = stations[stations["station_id"] == "43123005"].iloc[0]
    assert reus["station_type"] == "traffic"
    assert reus["county_id"] == "08"  # texto: conserva el cero
    assert reus["latitude"] == 41.150803


def test_save_silver_overwrites(tmp_path: Path) -> None:
    measurements = to_measurements(SAMPLE, DAY)
    save_silver(measurements, "measurements", DAY, tmp_path)
    path = save_silver(measurements, "measurements", DAY, tmp_path)
    assert len(pd.read_parquet(path)) == len(measurements)  # re-correr no duplica filas
