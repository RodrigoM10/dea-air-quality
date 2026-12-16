# Imagen de Airflow con el paquete air_quality instalado.
FROM apache/airflow:3.4.0

# La imagen base trabaja en /opt/airflow:
WORKDIR /opt/airflow

# dbt en un venv aparte: sus dependencias chocan con las de Airflow.
USER root
RUN python -m venv /opt/dbt_venv \
 && /opt/dbt_venv/bin/pip install --no-cache-dir "dbt-core==1.12.8" "dbt-redshift==1.11.2"
USER airflow

# 1) Dependencias.
COPY --chown=airflow:root pyproject.toml README.md ./

RUN mkdir -p src/air_quality && touch src/air_quality/__init__.py \
 && pip install --no-cache-dir . "apache-airflow==3.4.0"

# 2) Código. 
COPY --chown=airflow:root src/ ./src/

RUN pip install --no-cache-dir --no-deps --force-reinstall .
