# Calidad del aire en Cataluña: pipeline diario

Pipeline de datos que descarga todos los días las mediciones horarias de la red de vigilancia de la contaminación atmosférica de Cataluña (~75 estaciones, 11 contaminantes: NO2, O3, PM10, PM2.5, SO2, CO, H2S, benceno, entre otros), las guarda en un data lake local, las carga en Redshift y las modela con dbt para responder qué zonas superan los límites legales, a qué hora y cómo evoluciona la contaminación mes a mes.

> Estado: extract, transform, load, el modelado en dbt (estrella, snapshot SCD2 y marts) y el DAG de Airflow que lo corre todo están funcionando. Redshift tiene todo 2026 cargado (3.143.700 mediciones en el hecho).

**Demo en video (12 min):** [ver en Google Drive]([https://drive.google.com/...](https://drive.google.com/file/d/1dm2VgyuOKe7Cv1hrbSaU7d-PFnXtoQqm/view?usp=sharing))
Recorrido de punta a punta: levantar el entorno, correr el DAG, los datos en Redshift, el modelo en dbt y las respuestas a las cuatro preguntas.

## Preguntas de negocio
1. ¿Cuántas horas superan los límites legales por estación y mes? (NO2 200 µg/m³ horario, SO2 350 µg/m³, O3 180 µg/m³ umbral de información)
2. ¿Cuál es el horario pico de contaminación, y cómo cambia según el tipo de estación (tránsito, fondo, industrial)?
3. ¿Qué lugares tienen peor calidad del aire y cómo evoluciona mes a mes?
4. ¿Cómo son el H2S, el SO2 y el benceno en las estaciones industriales del polo petroquímico de Tarragona frente al resto de Cataluña?

Las respuestas están más abajo, en [Resultados](#resultados).

## Fuente de datos
- **API:** [Qualitat de l'aire als punts de mesurament automàtics](https://analisi.transparenciacatalunya.cat/resource/tasf-thgu.json), portal de datos abiertos de la Generalitat (Socrata). Sin key.
- **Pedido:** un GET por día: `?data=YYYY-MM-DDT00:00:00&$limit=5000`.
- **Respuesta:** una lista JSON con una fila por estación y contaminante (~400 por día) y 24 columnas horarias (`h01` a `h24`). Unas 9.100 mediciones por día al despivotar.
- **Histórico:** desde 1991. La API publica con unos 3 días de atraso.

### Supuestos sobre los datos
- **Las horas son locales.** `h01` a `h24` son las horas del día en hora local de Cataluña: la hora `N` es el promedio de `N-1:00` a `N:00` (`h09` = de 8:00 a 9:00). Se guardan como un número del 1 al 24 (`hour`), sin convertir a UTC, porque las preguntas son sobre el horario de la gente (el pico de tránsito de la mañana).
- **Cambio de hora.** El día del cambio de horario puede traer 23 o 25 horas. No se corrige: el check de filas por día lo tolera (ver [Checks de calidad](#checks-de-calidad)).
- **Atraso de publicación (`LAG_DAYS = 4`).** La API publica cada día con unos 3 días de atraso. El DAG procesa el día `data_interval_start - 4 días`: 3 de atraso y 1 de margen. Si un día todavía no está, la tarea se reintenta.
- **Datos que se corrigen después.** La Generalitat puede validar y corregir valores ya publicados. El pipeline toma la foto del día cuando lo procesa. Un Clear repite el día con el JSON que ya está en bronze, sin llamar a la API. Para traer una corrección hay que pedir el día de nuevo: Trigger en la UI con `force_extract` marcado (o `airflow dags trigger air_quality_daily -l <fecha> -c '{"force_extract": true}'`), o a mano `air-quality-extract --fecha <día> --force`. El load reemplaza el día en raw y el hecho de dbt reprocesa los últimos `lookback_days` (3) y cualquier día cuya cantidad de filas cambió. Si la corrección de un día más viejo solo cambia valores (mismas filas): `dbt build --select fct_measurement_hourly+ --vars '{lookback_days: 40}'`.
- **Una hora sin dato no es un cero.** Las horas vacías de la API se descartan en el transform, y los promedios y porcentajes se calculan sobre las horas medidas.

## Arquitectura

![alt text](image.png)


| Capa | Dónde | Qué tiene |
|---|---|---|
| Bronze | `data/bronze/air_quality/fecha=YYYY-MM-DD/response.json` | La respuesta de la API tal cual, validada |
| Silver | `data/silver/{stations,measurements}/fecha=YYYY-MM-DD/data.parquet` | Estaciones (una fila por estación) y mediciones en formato largo (estación × contaminante × hora) |
| Raw | Redshift: `raw_stations`, `raw_measurements` | Copia de silver, cargada con DELETE + INSERT por día |
| Staging | Redshift: `stg_stations`, `stg_measurements` (vistas) | Nombres en inglés, tipos y una clave por fila. Única capa que lee raw |
| Snapshot | Redshift: `snap_stations` | Historia de cada estación (SCD tipo 2) |
| Estrella | Redshift: `fct_measurement_hourly`, `dim_station`, `dim_pollutant`, `dim_geography`, `dim_date` | Hecho con el grano más fino y sus dimensiones |
| Marts | Redshift: `mart_*` (una tabla por pregunta) | Respuestas ya agregadas, listas para consultar |

Todo vive en un solo schema de Redshift, porque el usuario no tiene permiso para crear schemas: las capas se distinguen por el prefijo de la tabla.

La limpieza técnica (JSON a tabla, despivotar las 24 horas, números y unidades) se hace en Python antes de cargar. La lógica de negocio (límites, agregados, historia de las estaciones) se hace en SQL con dbt, dentro de Redshift: ETL liviano hasta raw y ELT en el warehouse.

Airflow orquesta `extract → transform → load → dbt_build` una vez por día (6:00 UTC). Cada corrida procesa el día `data_interval_start - 4 días`, por el atraso de publicación de la API, y termina con `dbt build --target prod`.

### Calidad e idempotencia
- **Validación antes de guardar** (`validate_response`): que sea una lista, que no esté vacía, un mínimo de 300 filas, que la fecha sea la pedida y que no haya pares (estación, contaminante) repetidos.
- **Reintentos:** un error de red o un 5xx se reintenta, y un 4xx falla enseguida. Un día todavía no publicado (`[]`) lanza `DataNotReadyError`, que Airflow reintenta.
- **Idempotencia:** bronze y silver sobrescriben la partición del día, Redshift borra e inserta el día en una transacción, y el hecho de dbt reemplaza días enteros. Re-correr una fecha no duplica filas.

### Transformación con dbt
La última tarea del DAG corre `dbt build --target prod`. Alcanza con una sola tarea porque dbt arma el grafo de dependencias a partir de los `ref()` y lo recorre en orden: seeds, staging, snapshot de estaciones, dimensiones, hecho y marts. Cada modelo corre sus tests apenas se construye, antes de que lo use el siguiente. Si un test falla, dbt no construye lo que depende de ese modelo y termina con error: la tarea falla, el DAG queda en rojo y las tablas de prod siguen con los datos del día anterior.

La alternativa es una tarea de Airflow por modelo (con Cosmos), que permite ver y reintentar cada modelo por separado. Para un proyecto de este tamaño no compensa la dependencia extra: el log de la tarea dice qué modelo o test falló.

`dbt_build` no se reintenta: un test que falla no se arregla solo. Después de corregir el dato o el modelo, se hace Clear de la tarea en la UI. El build es idempotente, así que repetirlo no duplica filas.

### Checks de calidad
Además de los tests de estructura (claves únicas y no nulas, relaciones, horas de 1 a 24, coordenadas dentro de Cataluña, grano de cada mart, el hecho con las mismas filas que staging), hay checks propios sobre los valores medidos. Corren en `dbt_build`, sobre `stg_measurements`: si uno con severidad `error` falla, dbt no construye el hecho ni los marts, la tarea queda en rojo y prod sigue con los datos del día anterior.

| Check | Umbral | Severidad |
|---|---|---|
| Valor medido ≥ 0 | 0 | error |
| Valor medido ≤ máximo físico del contaminante | `max_value` del seed `pollutant_limits` | error |
| Unidad igual a la del seed | `unit` del seed `pollutant_limits` | error |
| Mediciones por día (últimos `lookback_days` días) | 8.000 | warn: avisa en el log, el DAG sigue |
| Mediciones por día (últimos `lookback_days` días) | 4.500 | error: el día está a medias |

Los máximos son cotas físicas, no límites legales: un NO2 de 350 µg/m³ es una superación real y cuenta en el mart de superaciones; uno de 5.000 es un error de carga. Los umbrales de filas por día son vars de dbt (`min_rows_per_day_warn`, `min_rows_per_day_error`) y salen del profiling: un día normal tiene unas 9.000 mediciones.

Para ver qué filas hicieron fallar un check:
```bash
docker compose run --rm dbt show --select stg_measurements_value_in_pollutant_range
```

## Modelo de datos

### Esquema estrella

![Esquema estrella](docs/img/esquema_estrella.png)

- **Hecho `fct_measurement_hourly`:** una fila por estación, contaminante, día y hora, con el valor medido. Es el grano más fino de la API: todo lo demás se agrega en los marts. Es incremental con `delete+insert` por día: cada corrida reemplaza los últimos `lookback_days` (3) días enteros, con la misma regla de idempotencia que el load. Sortkey `measurement_date`.
- **`dim_station`:** una fila por versión de cada estación (SCD tipo 2, ver abajo), con su tipo, área, municipio, coordenadas y si pertenece al polo petroquímico.
- **`dim_pollutant`:** contaminante, unidad, límite horario y máximo físico (del seed `pollutant_limits`).
- **`dim_geography`:** municipio, comarca y provincia.
- **`dim_date`:** calendario sin huecos (año, mes, día de la semana, hábil o fin de semana).

El hecho no guarda si una hora supera el límite: eso se calcula en el mart contra el seed, así un cambio de límites no obliga a reprocesar el hecho.

### Estaciones con historia (SCD tipo 2)
El snapshot `snap_stations` guarda una versión nueva de una estación cuando cambia su tipo (tránsito, fondo, industrial), su área, su nombre o su municipio. Cada versión tiene `valid_from` y `valid_to`, y el hecho se une a la versión vigente el día de la medición: una medición cuenta con la clasificación que tenía la estación cuando se midió. Las coordenadas no abren versiones nuevas (son ajustes de decimales); `dim_station` muestra las últimas.

En todo 2026 ninguna estación cambió de atributos, así que hoy cada una tiene una sola versión. El mecanismo está probado con un cambio simulado (decisiones 020 y 021) y el DAG corre el snapshot todos los días.

### Seeds
| Seed | Qué tiene |
|---|---|
| `pollutant_limits` | Por contaminante: unidad, límite horario legal (NO2 200, SO2 350, O3 180 µg/m³) y máximo físico para los checks |
| `station_groups` | Estaciones del polo petroquímico (industriales del Tarragonès) |

Son datos de referencia que no vienen de la API: en un CSV versionado se cambian sin tocar SQL.

### Marts
| Mart | Pregunta | Una fila por |
|---|---|---|
| `mart_exceedances_monthly` | 1 | mes × estación × contaminante con límite horario (NO2, O3, SO2): horas medidas, horas sobre el límite, porcentaje y máximo |
| `mart_hourly_profile` | 2 | contaminante × tipo de estación × día hábil o fin de semana × hora: promedio y hora pico (`hour_rank = 1`) |
| `mart_county_monthly` | 3 | mes × comarca × contaminante: promedio, ranking entre comarcas, variación contra el mes anterior y días medidos |
| `mart_petrochemical_vs_rest` | 4 | mes × contaminante: promedio del polo y del resto lado a lado, y el ratio |

Los marts son tablas chicas (cientos de filas) que se reconstruyen enteras en cada build. Las consultas que responden cada pregunta están versionadas en `dbt/analyses/`, con el resultado en el comentario de arriba.

## Resultados
Con los datos de 2026 cargados en Redshift (consultas en `dbt/analyses/`):

1. **Superaciones.** El O3 es el único contaminante con superaciones recurrentes: 121 horas sobre el umbral de información (180 µg/m³) en 41 estaciones-mes, todas en verano y en estaciones lejos del tránsito, como Tona y Vic (15 a 16 horas en julio, 2% de las horas del mes). El máximo fue 269 µg/m³ en Badalona el 9/7: 2 horas sobre el umbral de alerta, que no llegan a episodio (la norma pide 3). El NO2 superó 200 µg/m³ solo 2 horas (máximo 206) y el SO2 nunca (máximo 177 de 350).
2. **Hora pico.** En días hábiles el NO2 pica de 8:00 a 9:00 en los tres tipos de estación; en las de tránsito es un 60% más alto que en las de fondo (36,7 contra 23,0 µg/m³). El fin de semana el pico de la mañana cae a la mitad o menos y el máximo pasa a la noche (22 a 23 h): el pico es del tránsito. Las estaciones industriales son pocas (11), así que sus resultados son indicios.
3. **Comarcas.** El liderazgo depende del contaminante: Barcelonès y el Vallès Occidental encabezan los de tráfico (NO2 8 meses, NOx 9), Bages las partículas (PM10 y PM2.5, 7 meses cada una) y Tarragonès el benceno los 12 meses. El O3 es máximo todo el año en Pallars Jussà, una comarca rural. En noviembre de 2026, el top de NO2 fue Barcelonès (23,6 µg/m³), Vallès Occidental (23,0) y Segrià (21,5).
4. **Polo petroquímico.** En 12 meses, las estaciones del polo de Tarragona registran 1,45 veces más SO2 que el resto de Cataluña (3,56 vs 2,44 µg/m³), y también más benceno (1,47x) y H2S (1,13x). En los contaminantes de tráfico (NO2, NOx, PM10) quedan por debajo, y el O3 es igual. La diferencia se explica por la actividad industrial, no por un aire peor en general.

## Cómo correrlo

### Requisitos
- [uv](https://docs.astral.sh/uv/) y Python 3.12
- Docker Desktop
- Acceso a Redshift (credenciales en `.env`)

### Configuración
```bash
cp .env.example .env    # completar las credenciales de Redshift y AIRFLOW_JWT_SECRET
uv sync
docker compose build    # imagen de Airflow con el paquete y dbt

#La imagen instala las dependencias desde `requirements.txt`, que se genera a partir de `uv.lock`. Así Airflow corre las mismas versiones que el entorno local y el CI. Si se agrega o cambia una dependencia:
```bash
uv lock
uv export --frozen --no-dev --no-emit-project --no-hashes -o requirements.txt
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
La UI no tiene login (SIMPLE_AUTH_MANAGER_ALL_ADMINS), por eso el puerto solo se publica en 127.0.0.1: no se puede entrar desde otra máquina de la red. Ver decisión 027.

Activar el DAG `air_quality_daily`. Para cargar días pasados (backfill), las fechas son las del intervalo de Airflow: procesan 4 días antes. El hecho de dbt incorpora solo los días del backfill aunque sean más viejos que los que ya tiene: reprocesa todo día con distinta cantidad de filas en staging y en el hecho (decisión 029).
```bash
docker compose exec airflow-scheduler airflow backfill create --dag-id air_quality_daily --from-date 2026-12-05 --to-date 2026-12-07
# carga del 1 al 3 de diciembre
```

### dbt
dbt corre dentro de la imagen, con las credenciales del `.env`, sin instalarlo en la máquina. A mano se trabaja en dev (las tablas llevan el prefijo `dev_`); prod (`--target prod`) lo corre solo Airflow.
```bash
docker compose run --rm dbt debug     # prueba la conexión a Redshift
docker compose run --rm dbt build     # seeds, modelos, snapshot y tests en dev: PASS=109
docker compose run --rm dbt show --select q2_no2_peak_hour    # una de las respuestas
docker compose run --rm dbt docs generate                     # documentación y linaje
```

### Tests y calidad de código
```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest
```
Los mismos chequeos corren en GitHub Actions en cada PR. Los tests de datos son los de dbt (`dbt build`).

## Estructura del repo
```
src/air_quality/    lógica del pipeline (extract, transform, load, conexión a Redshift)
dags/               DAG de Airflow (solo ordena las tareas)
dbt/
  models/staging/       stg_: vistas sobre raw
  models/intermediate/  int_: modelos auxiliares (efímeros)
  models/marts/         estrella (dim_, fct_) y marts (mart_)
  snapshots/            snap_stations (SCD2)
  seeds/                límites por contaminante y estaciones del polo
  tests/                tests singulares y genéricos propios
  analyses/             consultas que responden cada pregunta
tests/              tests unitarios, con fixtures de respuestas reales
notebooks/          profiling de los datos
docs/decisions.md   registro de decisiones de diseño
requirements.txt    dependencias exactas para la imagen (uv export de uv.lock)
```

## Stack y técnicas
**Stack:** Python 3.12 (uv, pandas, pyarrow), Apache Airflow 3, dbt-core con dbt-redshift, Amazon Redshift, Docker Compose, GitHub Actions.

| Técnica | Dónde está | Cómo verla |
|---|---|---|
| Data lake por capas (bronze JSON, silver Parquet) particionado por fecha | `src/air_quality/`, `data/` | Correr un día a mano y mirar `data/` |
| Pipeline diario incremental e idempotente | `dags/air_quality_daily.py` | Re-correr un día en Airflow: el `count(*)` no cambia |
| ELT en capas en el warehouse (raw → staging → estrella → marts) | `dbt/models/` | Linaje en `dbt docs generate` |
| Esquema estrella con hecho incremental | `dbt/models/marts/fct_*.sql`, `dim_*.sql` | [Diagrama](#esquema-estrella) |
| Dimensión con historia (SCD tipo 2) | `dbt/snapshots/snap_stations.yml`, `dim_station` | [Estaciones con historia](#estaciones-con-historia-scd-tipo-2) |
| Data marts por pregunta de negocio | `dbt/models/marts/mart_*.sql`, `dbt/analyses/` | `docker compose run --rm dbt show --select q1_exceedances_by_pollutant` |
| Checks de calidad que frenan el pipeline | `dbt/tests/generic/` | [Checks de calidad](#checks-de-calidad) |
| Tests unitarios, lint y tipos en CI | `tests/`, `.github/workflows/ci.yml` | Checks de cada PR |
| Una rama y un PR por cambio, con decisiones registradas | Pull requests, `docs/decisions.md` | Historial del repo |
 | Conexiones seguras (SSL obligatorio, UI solo local) | src/air_quality/db.py, dbt/profiles.yml, docker-compose.yaml | stl_connection_log en Redshift |

## Decisiones de diseño
Las decisiones y sus motivos están en [`docs/decisions.md`](docs/decisions.md). Las principales del modelado:
- 016: dbt en un venv aparte dentro de la imagen y todo en el schema propio, con prefijo `dev_` en dev.
- 019: staging como vistas; límites y polo petroquímico como seeds.
- 020: snapshot SCD2 de estaciones con estrategia `check`.
- 021: estrella con hecho incremental por día.
- 022: un mart por pregunta.
- 023: `dbt build` en una sola tarea del DAG.
- 024: checks de calidad como tests de dbt en staging.
- 026: la imagen (Airflow slim) instala las versiones exactas de `uv.lock`.
- 027: la UI de Airflow solo en localhost y SSL obligatorio a Redshift.
- 028 y 029: correcciones de la API con `force_extract` y backfill que el hecho toma solo.
- 030: prod corre dbt desde la carpeta montada.

### Idioma
- El código está en inglés: funciones, variables, módulos, tests, commits y ramas, y también las columnas y los modelos a partir de staging.
- Los términos del dominio sin una traducción estándar conservan su nombre original y se explican en este README (por ejemplo, comarca: división administrativa entre el municipio y la provincia).
- Docstrings, comentarios y documentación en español.

## Historia del proyecto
Las dos fuentes del proyecto salen de mi formación como ingeniero químico. El proyecto empezó con la API de precios de carburantes del Ministerio de España, un producto de la refinación del petróleo. Esa API responde 503 desde el 10/12/2026, así que el pipeline se migró a esta fuente manteniendo la misma arquitectura (decisión 010). Entre las alternativas elegí calidad del aire porque sigue en el mismo terreno: cómo se forman contaminantes como el NO2, el O3 o el SO2, qué límites los regulan y qué pasa alrededor de un polo petroquímico como el de Tarragona, que por eso tiene una pregunta propia. El estado con carburantes quedó en el tag [`v0.1-carburantes`](../../releases/tag/v0.1-carburantes).
