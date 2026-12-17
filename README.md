# Calidad del aire en Cataluña: pipeline diario

Pipeline de datos que descarga todos los días las mediciones horarias de la red de vigilancia de la contaminación atmosférica de la Cataluña (~75 estaciones, 11 contaminantes: NO2, O3, PM10, PM2.5, SO2, CO, H2S, benceno, entre otros), las guarda en un data lake local, las carga en Redshift y las modela para responder qué zonas superan los límites legales, a qué hora y cómo evoluciona la contaminación mes a mes.

## Preguntas de negocio
1. ¿Cuántas horas superan los límites legales por estación y mes? (NO2 200 µg/m³ horario, SO2 350 µg/m³, O3 180 µg/m³ umbral de información)
2. ¿Cual es el horario pico de contaminación, y cómo cambia según el tipo de estación (tránsito, fondo, industrial)?
3. ¿Qué lugares tienen peor calidad del aire y cómo evoluciona mes a mes?
4. ¿Cómo son el H2S, el SO2 y el benceno en las estaciones industriales del polo petroquímico de Tarragona frente al resto de Cataluña?

> Estado: extract, transform, load y el DAG de Airflow están funcionando. El modelado en dbt (estrella y marts) está en desarrollo.

## Fuente de datos
- **API:** [Qualitat de l'aire als punts de mesurament automàtics](https://analisi.transparenciacatalunya.cat/resource/tasf-thgu.json), portal de datos abiertos de la Generalitat (Socrata). Sin key.
- **Pedido:** un GET por día: `?data=YYYY-MM-DDT00:00:00&$limit=5000`.
- **Respuesta:** una lista JSON con una fila por estación y contaminante (~400 por día) y 24 columnas horarias (`h01` a `h24`). Unas 9.100 mediciones por día al despivotar.
- **Histórico:** desde 1991. La API publica con unos 3 días de atraso.

## Arquitectura

```
API ──extract──> bronze (JSON) ──transform──> silver (Parquet) ──load──> Redshift raw_ ──dbt──> dim_/fact_ ──> mart_
                           data/bronze/air_quality/      data/silver/                raw_stations
                           fecha=YYYY-MM-DD/             stations/                   raw_measurements
                                                         measurements/
```

| Capa | Dónde | Qué tiene |
|---|---|---|
| Bronze | `data/bronze/air_quality/fecha=YYYY-MM-DD/response.json` | La respuesta de la API tal cual, validada |
| Silver | `data/silver/{stations,measurements}/fecha=YYYY-MM-DD/data.parquet` | Estaciones (una fila por estación) y mediciones en formato largo (estación × contaminante × hora) |
| Raw | Redshift: `raw_stations`, `raw_measurements` | Copia de silver, cargada con DELETE + INSERT por día |
| Modelado | Redshift: `stg_`, `dim_`/`fact_`, `mart_` | dbt (en desarrollo) |

Airflow orquesta `extract → transform → load` una vez por día (6:00 UTC). Cada corrida procesa el día `data_interval_start - 4 días`, por el atraso de publicación de la API.

### Calidad e idempotencia
- **Validación antes de guardar** (`validate_response`): que sea una lista, que no esté vacía, un mínimo de 300 filas, que la fecha sea la pedida y que no haya pares (estación, contaminante) repetidos.
- **Reintentos:** un error de red o un 5xx se reintenta, y un 4xx falla enseguida. Un día todavía no publicado (`[]`) lanza `DataNotReadyError`, que Airflow reintenta.
- **Idempotencia:** bronze y silver sobrescriben la partición del día, y Redshift borra e inserta el día en una transacción. Re-correr una fecha no duplica filas.

### Checks de calidad en dbt
Además de los tests de estructura (claves únicas y no nulas, relaciones del esquema estrella, horas de 1 a 24, coordenadas dentro de Cataluña), dbt tiene checks propios sobre los valores medidos, en `stg_measurements`. Corren en la tarea `dbt_build` del DAG: si uno con severidad `error` falla, dbt no construye el hecho ni los marts, la tarea queda en rojo y prod sigue con los datos del día anterior.

| Check | Umbral | Severidad |
|---|---|---|
| Valor medido ≥ 0 | 0 | error |
| Valor medido ≤ máximo físico del contaminante | `max_value` del seed `pollutant_limits` | error |
| Unidad igual a la del seed | `unit` del seed `pollutant_limits` | error |
| Mediciones por día (últimos `lookback_days` días) | 8.000 | warn: avisa en el log, el DAG sigue |
| Mediciones por día (últimos `lookback_days` días) | 4.500 | error: el día está a medias |

Los máximos son cotas físicas, no límites legales: un NO2 de 350 µg/m³ es una superación real, y uno de 5.000 es un error de carga. La cota de PM10 es 2.000 µg/m³ porque en 2026 hubo episodios reales de más de 1.300 (decisión 024).

Para ver qué filas hicieron fallar un check:
```bash
docker compose run --rm dbt show --select stg_measurements_value_in_pollutant_range
```

## Cómo correrlo

### Requisitos
- [uv](https://docs.astral.sh/uv/) y Python 3.12
- Docker Desktop
- Acceso a Redshift (credenciales en `.env`)

### Configuración
```bash
cp .env.example .env    # completar las credenciales de Redshift y AIRFLOW_JWT_SECRET
uv sync
```

### Correr un día a mano
```bash
uv run air-quality-extract --fecha 2026-12-01
uv run air-quality-transform --fecha 2026-12-01
uv run --env-file .env air-quality-load --fecha 2026-12-01
```

### Airflow
```bash
docker compose up -d    # UI en http://localhost:8080
```
Activar el DAG `air_quality_daily`. Para cargar días pasados (backfill), las fechas son las del intervalo de Airflow: procesan 4 días antes.
```bash
docker compose exec airflow-scheduler airflow backfill create --dag-id air_quality_daily --from-date 2026-12-05 --to-date 2026-12-07
# carga del 1 al 3 de diciembre
```

### Tests y calidad de código
```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest
```
Los mismos chequeos corren en GitHub Actions en cada PR.

## Estructura del repo
```
src/air_quality/    lógica del pipeline (extract, transform, load, conexión a Redshift)
dags/               DAG de Airflow (solo ordena las tareas)
tests/              tests unitarios, con fixtures de respuestas reales
notebooks/          chequeos exploratorios
docs/decisions.md   registro de decisiones de diseño
```

## Decisiones de diseño
Las decisiones y sus motivos están en [`docs/decisions.md`](docs/decisions.md).

### Idioma
- El código está en inglés: funciones, variables, módulos, tests, commits y ramas, y también las columnas y los modelos a partir de staging.
- Los términos del dominio sin una traducción estándar conservan su nombre original y se explican en este README.
- Docstrings, comentarios y documentación en español.

## Historia del proyecto
El proyecto empezó con la API de precios de carburantes del Ministerio de España. Esa API responde 503 desde el 10/12/2026, así que el pipeline se migró a esta fuente manteniendo la misma arquitectura (decisión 010). El estado con carburantes quedó en el tag [`v0.1-carburantes`](../../releases/tag/v0.1-carburantes).
