"""Transformación bronze -> silver: del JSON crudo de la API a dos tablas Parquet."""

import argparse
import json
import logging
import os
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

# Campos de la estación que pasan a silver:: nombre en la API -> nombre en silver.
STATION_COLUMNS = {
    "IDEESS": "station_id",
    "Rótulo": "brand",
    "Dirección": "address",
    "Localidad": "locality",
    "Municipio": "municipality",
    "IDMunicipio": "municipality_id",
    "Provincia": "province",
    "IDProvincia": "province_id",
    "IDCCAA": "ccaa_id",
    "C.P.": "postal_code",
    "Latitud": "latitude",
    "Longitud (WGS84)": "longitude",
    "Horario": "schedule",
}

# Todas las claves de precio empiezan así: "Precio Gasoleo A", "Precio Gasolina 95 E5", ...
PRICE_PREFIX = "Precio "


def parse_number(value: str) -> float | None:
    """Convierte un número con coma decimal ("1,459") a float. Si viene vacío, devuelve None."""
    value = value.strip()
    if value == "":
        return None
    return float(value.replace(",", "."))


def to_stations(data: dict[str, Any], day: date) -> pd.DataFrame:
    """Arma la tabla de estaciones: una fila por estación, con columnas en inglés."""
    rows = []
    for station in data["ListaEESSPrecio"]:
        row: dict[str, Any] = {"day": day}
        for api_name, column in STATION_COLUMNS.items():
            row[column] = station.get(api_name, "").strip()
        row["latitude"] = parse_number(row["latitude"])
        row["longitude"] = parse_number(row["longitude"])
        rows.append(row)
    return pd.DataFrame(rows)


def to_prices(data: dict[str, Any], day: date) -> pd.DataFrame:
    """Arma la tabla de precios en formato largo: una fila por estación y producto con precio."""
    rows = []
    for station in data["ListaEESSPrecio"]:
        for key, value in station.items():
            if not key.startswith(PRICE_PREFIX):
                continue
            price = parse_number(value)
            if price is None:  # la estación no vende ese producto
                continue
            rows.append(
                {
                    "day": day,
                    "station_id": station["IDEESS"],
                    "product": key.removeprefix(PRICE_PREFIX),
                    "price": price,
                }
            )
    return pd.DataFrame(rows, columns=["day", "station_id", "product", "price"])


def save_silver(df: pd.DataFrame, table: str, day: date, base_dir: Path) -> Path:
    """Guarda la tabla en silver/<table>/fecha=YYYY-MM-DD/data.parquet, sobrescribiendo."""
    path = base_dir / "silver" / table / f"fecha={day.isoformat()}" / "data.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return path


def run_day(day: date, base_dir: Path) -> None:
    """Lee el JSON de bronze de una fecha y escribe las tablas de estaciones y precios."""
    raw_path = base_dir / "bronze" / "hist" / f"fecha={day.isoformat()}" / "response.json"
    data = json.loads(raw_path.read_text(encoding="utf-8"))
    logger.info("Guardado %s", save_silver(to_stations(data, day), "stations", day, base_dir))
    logger.info("Guardado %s", save_silver(to_prices(data, day), "prices", day, base_dir))


def main() -> None:
    """Punto de entrada del comando carburantes-transform."""
    parser = argparse.ArgumentParser(description="Transforma bronze (JSON) a silver (Parquet)")
    parser.add_argument("--fecha", type=date.fromisoformat, required=True, help="YYYY-MM-DD")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_day(args.fecha, Path(os.getenv("CARBURANTES_DATA_DIR", "data")))


if __name__ == "__main__":
    main()
