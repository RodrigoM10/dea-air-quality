import argparse
import json
import logging
import os
import time
from datetime import date
from pathlib import Path
from typing import Any

import requests

from air_quality.constants import BASE_URL, DATASET, MIN_ROWS, ROW_LIMIT, TIMEOUT
from air_quality.errors import ApiUnavailableError, DataNotReadyError, InvalidResponseError

logger = logging.getLogger(__name__)
# Columnas horarias de la API
HOURS = [f"h{h:02d}" for h in range(1, 25)]


def validate_response(data: Any, day: date, min_rows: int = MIN_ROWS) -> None:
    """
    Verifica que la respuesta de la API esté completa y sea del día pedido.

    Es una función pura: no usa red ni disco, así que se testea con listas
    armadas a mano.

    Args:
        data: JSON de la respuesta, ya parseado. Tiene que ser una lista de filas
            (una por estación y contaminante).
        day: Día que se pidió.
        min_rows: Cantidad mínima de filas para considerar la respuesta completa.

    Raises:
        DataNotReadyError: Si la lista viene vacía (el día todavía no se publicó).
        InvalidResponseError: Si falla alguna otra regla, incluido un par
         (codi_eoi, contaminant) repetido con valores horarios distintos.
         Un par repetido con valores idénticos se acepta con un warning.
         Una fila sin ningún valor horario no cuenta para los duplicados
         (no aporta mediciones) y se registra con un warning.
    """
    if not isinstance(data, list):
        raise InvalidResponseError(f"Response is not a list: {type(data).__name__}")

    if len(data) == 0:
        raise DataNotReadyError(f"No rows for {day.isoformat()}: not published yet")

    if len(data) < min_rows:
        raise InvalidResponseError(f"Too few rows: got {len(data)}, expected at least {min_rows}")

    # "data" viene como "2026-12-01T00:00:00.000": solo importa la parte de la fecha.
    days = {str(row.get("data", ""))[:10] for row in data}
    if days != {day.isoformat()}:
        raise InvalidResponseError(
            f"Response dates {sorted(days)} do not match requested date {day.isoformat()!r}"
        )

    # Filas sin ninguna hora: no generan mediciones en silver, así que no compiten
    # con la fila que sí trae datos (caso Barcelona (Navas), marzo de 2026).
    with_values = [row for row in data if any(row.get(h) is not None for h in HOURS)]
    empty = len(data) - len(with_values)
    if empty:
        logger.warning("%d rows without hourly values, ignored for duplicate check", empty)

    values_by_key: dict[tuple[Any, Any], set[tuple[Any, ...]]] = {}
    for row in with_values:
        key = (row.get("codi_eoi"), row.get("contaminant"))
        values_by_key.setdefault(key, set()).add(tuple(row.get(h) for h in HOURS))

    conflicting = sorted(k for k, values in values_by_key.items() if len(values) > 1)
    if conflicting:
        raise InvalidResponseError(
            f"Duplicated (codi_eoi, contaminant) with different values: {conflicting}"
        )

    repeated = len(with_values) - len(values_by_key)
    if repeated:
        logger.warning(
            "%d duplicated rows with identical values, kept for silver to dedupe", repeated
        )


def fetch_day(day: date, attempts: int = 3, wait: float = 2.0) -> Any:
    """Pide un día a la API. Reintenta ante error de red o 5xx; un 4xx falla enseguida."""
    url = f"{BASE_URL}/{DATASET}"
    params = {"data": f"{day.isoformat()}T00:00:00", "$limit": str(ROW_LIMIT)}
    for attempt in range(1, attempts + 1):
        try:
            resp = requests.get(url, params=params, timeout=TIMEOUT)
            if resp.status_code < 500:
                resp.raise_for_status()  # 4xx: lanza HTTPError y sale, sin reintentar
                return resp.json()
            logger.warning("Intento %d/%d: status %d", attempt, attempts, resp.status_code)
        except (requests.Timeout, requests.ConnectionError) as e:
            logger.warning("Intento %d/%d: error de red: %s", attempt, attempts, e)
        if attempt < attempts:
            time.sleep(wait * attempt)
    raise ApiUnavailableError(f"La API no respondió bien después de {attempts} intentos: {url}")


def save_raw(data: list[dict[str, Any]], day: date, base_dir: Path) -> Path:
    folder = base_dir / "bronze" / "air_quality" / f"fecha={day.isoformat()}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "response.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def run_day(day: date, base_dir: Path, force: bool = False) -> None:
    """Descarga, valida y guarda un día en bronze.

    Si el día ya está en bronze no se vuelve a pedir: así repetir una corrida (por ejemplo,
    después de un error de dbt) no llama a la API. La Generalitat puede corregir valores ya
    publicados; para traer la corrección se usa force=True, que pide el día de nuevo y
    reemplaza el archivo. Si la respuesta nueva no pasa la validación, el archivo anterior
    queda como estaba.
    """
    path = base_dir / "bronze" / "air_quality" / f"fecha={day.isoformat()}" / "response.json"
    if path.exists() and not force:
        logger.info("%s ya existe, no se descarga de nuevo (usar --force para pedirlo)", path)
        return
    data = fetch_day(day)
    validate_response(data, day)
    save_raw(data, day, base_dir)
    logger.info("Guardadas %d filas en %s", len(data), path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extrae un día de calidad del aire.")
    parser.add_argument("--fecha", type=date.fromisoformat, required=True, help="YYYY-MM-DD")
    parser.add_argument(
        "--force", action="store_true", help="pedir el día aunque ya esté en bronze"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_day(args.fecha, Path(os.getenv("DATA_DIR", "data")), force=args.force)
