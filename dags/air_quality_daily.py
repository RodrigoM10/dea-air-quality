"""DAG diario: extrae un día de la API, lo pasa a Parquet, lo carga en Redshift y corre dbt.

Cada corrida procesa el día data_interval_start - LAG_DAYS, porque la API publica cada
día con unos 3 días de atraso. La lógica vive en src/air_quality/ (con tests) y en dbt/;
este archivo solo decide el orden y los reintentos.
"""

import os
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import requests
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import CronDataIntervalTimetable, Param, dag, task
from airflow.sdk.exceptions import AirflowFailException

from air_quality import extract, load, transform
from air_quality.errors import InvalidResponseError

BASE_DIR = Path(os.getenv("DATA_DIR", "data"))

# La API publica con ~3 días de atraso (el 14/12 el último día era el 11/12): se deja 1 de margen.
LAG_DAYS = 4

# dbt está instalado en un venv aparte dentro de la imagen y el proyecto se monta en
# /opt/airflow/dbt (decisión 016). La conexión sale de las variables REDSHIFT_* del .env.
DBT_BIN = "/opt/dbt_venv/bin/dbt"
DBT_PROJECT_DIR = "/opt/airflow/dbt"


@dag(
    # Todos los días a las 6:00 UTC se procesa el día de hace LAG_DAYS + 1 días.
    schedule=CronDataIntervalTimetable("0 6 * * *", timezone="UTC"),
    start_date=datetime(2026, 11, 1),  # desde acá se puede hacer backfill
    catchup=False,  # no corre todos los días pasados al activarlo ; eso se hace con backfill
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["air_quality"],
    # Al disparar a mano (Trigger en la UI o -c '{"force_extract": true}'), pide el día a la
    # API aunque ya esté en bronze: así llega una corrección de la Generalitat.
    params={"force_extract": Param(False, type="boolean")},
)
def air_quality_daily() -> None:
    @task
    def extract_day(
        data_interval_start: datetime | None = None, params: dict[str, Any] | None = None
    ) -> str:
        """Baja el día de la API a bronze. Un 4xx o una respuesta inválida fallan sin reintentos.

        Si el día todavía no se publicó (DataNotReadyError), la tarea falla normal y Airflow
        la reintenta.
        """
        assert data_interval_start is not None
        day = data_interval_start.date() - timedelta(days=LAG_DAYS)
        try:
            force = bool(params and params.get("force_extract"))
            extract.run_day(day, BASE_DIR, force=force)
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

    # Una sola tarea para todo dbt: build recorre el grafo de dependencias (seeds, staging,
    # snapshot, dimensiones, hecho, marts) y corre los tests de cada nodo apenas se construye.
    # Si un test falla, dbt saltea lo que depende de ese nodo y termina con código 1, que hace
    # fallar la tarea y la corrida del DAG.
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{DBT_BIN} build --target prod",
        cwd=DBT_PROJECT_DIR,
        env={
            # Los archivos que genera prod quedan dentro del contenedor y no pisan los de dev
            # en la carpeta dbt/ montada (target/ y logs/ de los comandos que se corren a mano).
            "DBT_TARGET_PATH": "/tmp/dbt/target",
            "DBT_LOG_PATH": "/tmp/dbt/logs",
            "DBT_USE_COLORS": "false",  # el log de Airflow muestra los códigos de color como texto
            "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
        },
        append_env=True,  # suma estas variables a las del contenedor (REDSHIFT_*, DBT_PROFILES_DIR)
        # Un test que falla o un SQL con error fallan igual al reintentar: se corrige y se vuelve
        # a correr a mano (Clear). El build es idempotente: repetirlo no duplica nada.
        retries=0,
        # Una consulta colgada no deja trabado al DAG (con max_active_runs=1 frenaría los días
        # siguientes).
        execution_timeout=timedelta(minutes=30),
    )

    load_day(transform_day(extract_day())) >> dbt_build


air_quality_daily()
