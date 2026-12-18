"""Conexión a Redshift."""

import os

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL


def get_engine() -> Engine:
    """Crea la conexión a Redshift con los datos de las variables de entorno.

    No se conecta todavía: SQLAlchemy abre la conexión recién cuando se usa.

    Raises:
        KeyError: Si falta alguna variable REDSHIFT_* (revisá tu .env).
    """
    url = URL.create(
        drivername="redshift+psycopg2",  # Redshift habla el protocolo de PostgreSQL
        host=os.environ["REDSHIFT_HOST"],
        port=int(os.environ["REDSHIFT_PORT"]),
        database=os.environ["REDSHIFT_DB"],
        username=os.environ["REDSHIFT_USER"],
        password=os.environ["REDSHIFT_PASSWORD"],
        query={"sslmode": "require"},
    )
    return create_engine(url)


def get_schema() -> str:
    """Devuelve el schema propio en Redshift (el único con permisos de escritura)."""
    return os.environ["REDSHIFT_SCHEMA"]


def check_connection() -> None:
    """Se conecta, pregunta la versión y lista las tablas del schema propio."""
    schema = get_schema()
    with get_engine().connect() as conn:
        version = conn.execute(text("SELECT version()")).scalar()
        tables = conn.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = :schema"),
            {"schema": schema},
        ).scalars()
        print(f"Conectado: {version}")
        print(f"Tablas en {schema}: {list(tables)}")


if __name__ == "__main__":
    check_connection()
