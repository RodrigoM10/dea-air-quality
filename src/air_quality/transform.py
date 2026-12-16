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

# Campos de la estación que pasan a silver: nombre en la API -> nombre en silver.
STATION_COLUMNS = {
    "codi_eoi": "station_id",
    "nom_estacio": "station_name",
    "tipus_estacio": "station_type",
    "area_urbana": "area_type",
    "codi_ine": "municipality_id",
    "municipi": "municipality",
    "codi_comarca": "county_id",
    "nom_comarca": "county",
    "altitud": "altitude",
    "latitud": "latitude",
    "longitud": "longitude",
}

# Columnas horarias: "h01" es la hora de 00:00 a 01:00, ..., "h24" la de 23:00 a 24:00.
HOURS = range(1, 25)

# La API escribe la misma unidad de dos formas ("ug/m3" y "µg/m3"): se deja una sola.
UNITS = {"ug/m3": "µg/m3"}


def parse_coordinates(record: dict[str, Any]) -> tuple[float | None, float | None]:
    """Devuelve (latitud, longitud) de una fila de la API.

    Usa geocoded_column, que trae números. latitud y longitud son texto y algunos días
    llegan sin el punto decimal ("4142611"). Si no hay geocoded_column, usa esos dos.
    """
    point = record.get("geocoded_column")
    if point:
        longitude, latitude = point["coordinates"]  # GeoJSON: primero la longitud
        return float(latitude), float(longitude)
    return parse_number(record.get("latitud", "")), parse_number(record.get("longitud", ""))


def parse_number(value: str) -> float | None:
    """Convierte un número en texto ("1.5" o "1,5") a float. Si viene vacío, devuelve None."""
    value = value.strip()
    if value == "":
        return None
    return float(value.replace(",", "."))


def to_stations(data: list[dict[str, Any]], day: date) -> pd.DataFrame:
    """Arma la tabla de estaciones: una fila por estación, con columnas en inglés.

    La API trae una fila por estación y contaminante, así que cada estación aparece
    varias veces: se queda la primera.
    """
    rows = []
    for record in data:
        row: dict[str, Any] = {"day": day}
        for api_name, column in STATION_COLUMNS.items():
            row[column] = record.get(api_name, "").strip()
        row["altitude"] = parse_number(row["altitude"])
        row["latitude"], row["longitude"] = parse_coordinates(record)
        rows.append(row)
    return pd.DataFrame(rows).drop_duplicates(subset="station_id", ignore_index=True)


def to_measurements(data: list[dict[str, Any]], day: date) -> pd.DataFrame:
    """Arma la tabla de mediciones en formato largo: una fila por estación, contaminante y hora.

    Si una hora no tiene medición, la API no manda esa clave: esa hora se descarta.
    """
    rows = []
    for record in data:
        unit = record.get("unitats", "").strip()
        for hour in HOURS:
            value = record.get(f"h{hour:02d}")
            if value is None:  # la estación no midió en esa hora
                continue
            rows.append(
                {
                    "day": day,
                    "station_id": record["codi_eoi"],
                    "pollutant": record["contaminant"],
                    "pollutant_code": record["magnitud"],
                    "unit": UNITS.get(unit, unit),
                    "hour": hour,
                    "value": parse_number(value),
                }
            )
    columns = ["day", "station_id", "pollutant", "pollutant_code", "unit", "hour", "value"]
    df = pd.DataFrame(rows, columns=columns)
    key = ["station_id", "pollutant", "hour"]
    conflict = df.groupby(key)["value"].transform("nunique") > 1
    if conflict.any():
        logger.warning(
            "%d hours with conflicting values dropped", df[conflict][key].drop_duplicates().shape[0]
        )
    return df[~conflict].drop_duplicates(subset=key, ignore_index=True)


def save_silver(df: pd.DataFrame, table: str, day: date, base_dir: Path) -> Path:
    """Guarda la tabla en silver/<table>/fecha=YYYY-MM-DD/data.parquet, sobrescribiendo."""
    path = base_dir / "silver" / table / f"fecha={day.isoformat()}" / "data.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return path


# Campos sin los cuales una fila no se puede usar en silver.
REQUIRED_FIELDS = ("codi_eoi", "contaminant", "magnitud")


def drop_incomplete_rows(data: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Descarta las filas a las que les falta un campo obligatorio (decisión 019).

    En marzo de 2026 la API manda filas sin contaminante, nombre de estación ni unidad,
    y con coordenadas en 0: no se puede saber qué miden.
    """
    complete = [r for r in data if all(r.get(f) not in (None, "") for f in REQUIRED_FIELDS)]
    if len(complete) < len(data):
        logger.warning(
            "%d rows without %s dropped", len(data) - len(complete), "/".join(REQUIRED_FIELDS)
        )
    return complete


def run_day(day: date, base_dir: Path) -> None:
    """Lee el JSON de bronze de una fecha y escribe las tablas de estaciones y mediciones."""
    raw_path = base_dir / "bronze" / "air_quality" / f"fecha={day.isoformat()}" / "response.json"
    data = drop_incomplete_rows(json.loads(raw_path.read_text(encoding="utf-8")))
    logger.info("Guardado %s", save_silver(to_stations(data, day), "stations", day, base_dir))
    logger.info(
        "Guardado %s", save_silver(to_measurements(data, day), "measurements", day, base_dir)
    )


def main() -> None:
    """Punto de entrada del comando air-quality-transform."""
    parser = argparse.ArgumentParser(description="Transforma bronze (JSON) a silver (Parquet)")
    parser.add_argument("--fecha", type=date.fromisoformat, required=True, help="YYYY-MM-DD")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_day(args.fecha, Path(os.getenv("DATA_DIR", "data")))


if __name__ == "__main__":
    main()
