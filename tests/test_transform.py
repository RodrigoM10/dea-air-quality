"""Tests de la transformación bronze -> silver, usando una muestra real de la API."""

import json
from datetime import date
from pathlib import Path

import pandas as pd

from air_quality.transform import parse_number, save_silver, to_prices, to_stations

DAY = date(2026, 11, 20)
SAMPLE = json.loads(
    (Path(__file__).parent / "fixtures" / "hist_sample.json").read_text(encoding="utf-8")
)


def test_parse_number() -> None:
    assert parse_number("1,459") == 1.459
    assert parse_number("-2,519194") == -2.519194
    assert parse_number("") is None


def test_to_prices_skips_empty_prices() -> None:
    prices = to_prices(SAMPLE, DAY)
    # 2 estaciones con 2 productos cada una; los otros 21 precios vienen vacíos
    assert len(prices) == 4
    row = prices[(prices["station_id"] == "14209") & (prices["product"] == "Gasoleo A")]
    assert row["price"].iloc[0] == 1.909


def test_to_stations_cleans_fields() -> None:
    stations = to_stations(SAMPLE, DAY)
    first = stations.iloc[0]
    assert first["station_id"] == "14209"
    assert first["locality"] == "ALEGRIA-DULANTZI"  # sin los espacios del final
    assert first["province_id"] == "01"  # texto: conserva el cero
    assert first["latitude"] == 42.842917


def test_save_silver_overwrites(tmp_path: Path) -> None:
    prices = to_prices(SAMPLE, DAY)
    save_silver(prices, "prices", DAY, tmp_path)
    path = save_silver(prices, "prices", DAY, tmp_path)
    assert len(pd.read_parquet(path)) == 4  # re-correr no duplica filas
