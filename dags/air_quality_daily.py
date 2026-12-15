"""DAG diario: extrae un día de la API, lo pasa a Parquet y lo carga en Redshift.

Cada corrida procesa el día data_interval_start - LAG_DAYS, porque la API publica cada
día con unos 3 días de atraso. La lógica vive en
src/air_quality/ (con tests); este archivo solo decide el orden y los reintentos.
"""

import os
from datetime import date, datetime, timedelta
from pathlib import Path

import requests
from airflow.sdk import CronDataIntervalTimetable, dag, task
from airflow.sdk.exceptions import AirflowFailException

from air_quality import extract, load, transform
from air_quality.errors import InvalidResponseError

BASE_DIR = Path(os.getenv("DATA_DIR", "data"))

# La API publica con ~3 días de atraso (el 14/12 el último día era el 11/12): se deja 1 de margen.
LAG_DAYS = 4


@dag(
    # Todos los días a las 6:00 UTC se procesa el día de hace LAG_DAYS + 1 días.
    schedule=CronDataIntervalTimetable("0 6 * * *", timezone="UTC"),
    start_date=datetime(2026, 11, 1),  # desde acá se puede hacer backfill
    catchup=False,  # no corre todos los días pasados al activarlo ; eso se hace con backfill
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["air_quality"],
)
def air_quality_daily() -> None:
    @task
    def extract_day(data_interval_start: datetime | None = None) -> str:
        """Baja el día de la API a bronze. Un 4xx o una respuesta inválida fallan sin reintentos.

        Si el día todavía no se publicó (DataNotReadyError), la tarea falla normal y Airflow
        la reintenta.
        """
        assert data_interval_start is not None
        day = data_interval_start.date() - timedelta(days=LAG_DAYS)
        try:
            extract.run_day(day, BASE_DIR)
        except (requests.HTTPError, InvalidResponseError) as e:
            # Reintentar no cambia un pedido mal hecho ni una respuesta incompleta.
            raise AirflowFailException(str(e)) from e
        return day.isoformat()

    @task
    def transform_day(day: str) -> str:
        """Pasa el JSON de bronze a las tablas Parquet de silver."""
        transform.run_day(date.fromisoformat(day), BASE_DIR)
        return day

    @task
    def load_day(day: str) -> None:
        """Carga las tablas de silver en Redshift (DELETE + INSERT del día)."""
        load.run_day(date.fromisoformat(day), BASE_DIR)

    load_day(transform_day(extract_day()))


air_quality_daily()
