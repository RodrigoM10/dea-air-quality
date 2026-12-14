# Imagen de Airflow con el paquete carburantes instalado, para que los DAGs puedan importarlo.
FROM apache/airflow:3.4.0

COPY --chown=airflow:root pyproject.toml README.md ./
COPY --chown=airflow:root src/ ./src/

# Se fija la versión de Airflow en el mismo pip install para que pip no actualice
# librerías que Airflow necesita y lo rompa.
RUN pip install --no-cache-dir . "apache-airflow==3.4.0"
