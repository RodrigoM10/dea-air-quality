import argparse
import json
import logging
import os
import time
from datetime import date
from pathlib import Path
from typing import Any

import requests

from carburantes.constants import BASE_URL, HEADERS, HIST_ENDPOINT, MIN_STATIONS, TIMEOUT
from carburantes.errors import ApiUnavailableError, InvalidResponseError

logger = logging.getLogger(__name__)


def validate_response(data: dict[str, Any], day: date, min_stations: int = MIN_STATIONS) -> None:
    """
    Verifica que la respuesta de la API esté completa y sea del día pedido.

    Es una función pura: no usa red ni disco, así que se testea con diccionarios
    armados a mano.

    Args:
        data: JSON de la respuesta del endpoint histórico, ya parseado.
        day: Día que se pidió.
        min_stations: Cantidad mínima de estaciones para considerar la respuesta completa.

    Raises:
        InvalidResponseError: Si falla alguna regla. El mensaje dice cuál.
    """
    result = data.get("ResultadoConsulta")
    if result != "OK":
        raise InvalidResponseError(f"ResultadoConsulta is not OK: {result!r}")

    stations = data.get("ListaEESSPrecio")
    if not isinstance(stations, list):
        raise InvalidResponseError("ListaEESSPrecio is missing or is not a list")

    if len(stations) < min_stations:
        raise InvalidResponseError(
            f"Too few stations: got {len(stations)}, expected at least {min_stations}"
        )

    # "Fecha" viene como "01/12/2026 0:00:00": solo importa la parte de la fecha.
    response_day = str(data.get("Fecha") or "").split(" ")[0]
    expected_day = day.strftime("%d/%m/%Y")
    if response_day != expected_day:
        raise InvalidResponseError(
            f"Response date {response_day!r} does not match requested date {expected_day!r}"
        )

    ids = [station.get("IDEESS") for station in stations]
    if len(ids) != len(set(ids)):
        raise InvalidResponseError(f"Duplicated IDEESS: {len(ids) - len(set(ids))} repeated")


def fetch_hist(day: date, attempts: int = 3, wait: float = 2.0) -> dict[str, Any]:
    url = f"{BASE_URL}/{HIST_ENDPOINT}/{day:%d-%m-%Y}"
    for attempt in range(1, attempts + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
            if resp.status_code < 500:
                resp.raise_for_status()  # 4xx: lanza HTTPError y sale, sin reintentar
                return resp.json()
            logger.warning("Intento %d/%d: status %d", attempt, attempts, resp.status_code)
        except (requests.Timeout, requests.ConnectionError) as e:
            logger.warning("Intento %d/%d: error de red: %s", attempt, attempts, e)
        if attempt < attempts:
            time.sleep(wait * attempt)
    raise ApiUnavailableError(f"La API no respondió bien después de {attempts} intentos: {url}")


def save_raw(data: dict[str, Any], day: date, base_dir: Path) -> Path:
    folder = base_dir / "bronze" / "hist" / f"fecha={day.isoformat()}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "response.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def run_day(day: date, base_dir: Path) -> None:
    """Descarga, valida y guarda un día en bronze. Si ya está guardado, no lo vuelve a pedir.

    El histórico de un día pasado no cambia, así que re-correr no necesita llamar a la API.
    """
    path = base_dir / "bronze" / "hist" / f"fecha={day.isoformat()}" / "response.json"
    if path.exists():
        logger.info("%s ya existe, no se descarga de nuevo", path)
        return
    data = fetch_hist(day)
    validate_response(data, day)
    save_raw(data, day, base_dir)
    logger.info("Guardadas %d estaciones en %s", len(data["ListaEESSPrecio"]), path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extrae un día de precios de carburantes.")
    parser.add_argument("--fecha", type=date.fromisoformat, required=True, help="YYYY-MM-DD")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_day(args.fecha, Path(os.getenv("CARBURANTES_DATA_DIR", "data")))
