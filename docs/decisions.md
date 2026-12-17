# Decisiones de diseño

## 001 · Idioma del proyecto (2026-12-10)
**Decisión:** código en inglés; docstrings, comentarios y documentación en español. Los datos de la fuente conservan sus nombres originales en las capas crudas.
**Por qué:** el código en inglés es el estándar de la industria; el equipo docente lee en español.

## 002 · Validación de la respuesta de la API (2026-12-10)
**Decisión:** `validate_response` revisa, en orden: `ResultadoConsulta == "OK"`, que exista la lista, un mínimo de 10.000 estaciones, la fecha y que no haya `IDEESS` repetidos.
**Por qué:** la API puede devolver 200 con una lista vacía, así que el status HTTP no alcanza. Un día completo trae entre ~11.300 y ~11.550 estaciones (noviembre de 2026).

## 003 · Reintentos y guardado en bronze (2026-12-13)
**Decisión:** `fetch_hist` reintenta hasta 3 veces solo ante timeout, falta de conexión o error 5xx. Un 4xx falla enseguida. La respuesta se guarda tal cual en `bronze/hist/fecha=YYYY-MM-DD/response.json`, sobrescribiendo.
**Por qué:** un 5xx o un corte de red pueden arreglarse solos; un 4xx es un pedido mal hecho y reintentarlo no cambia nada. Sobrescribir hace que re-correr un día no duplique datos.
**Reemplazada por 011.**

## 004 · Redshift compartido, un solo schema (2026-12-13)
**Decisión:** conexión con SQLAlchemy + psycopg2, credenciales solo por variables de entorno. Las capas se separan con prefijos de tabla (`raw_`, `dim_`/`fact_`, `mart_`) dentro del schema propio.
**Por qué:** el cluster de la cátedra no da permiso para crear schemas. Redshift habla el protocolo de PostgreSQL, así que alcanza con el driver estándar.

## 005 · Silver en Parquet, dos tablas (2026-12-13)
**Decisión:** `transform.py` lee el JSON de bronze y escribe `silver/stations` (una fila por estación) y `silver/prices` (formato largo: una fila por estación y producto con precio). Los precios vacíos se descartan, las comas decimales pasan a punto y los IDs quedan como texto. Sobrescribe la partición del día.
**Por qué:** el formato largo deja agregar productos nuevos sin cambiar columnas y simplifica las preguntas de gold. Los IDs como texto conservan ceros a la izquierda (`"01"`). Parquet guarda tipos y ocupa mucho menos que JSON.
**Reemplazada por 012.**

## 006 · Desarrollo con datos de muestra por caída de la API (2026-12-13)
**Contexto:** desde el 10/12/2026 la API REST del Ministerio responde 503 en todos sus endpoints (verificado el 10/12 y el 13/12). El servidor responde, pero el servicio REST no.
**Decisión:** mientras dure la caída, silver y la carga a Redshift sedesarrollan con `tests/fixtures/hist_sample.json`, una respuesta en miniatura armada con 2 estaciones reales copiadas de respuestas anteriores de la API. Se copia a mano en `bronze/hist/fecha=2026-11-20/` para probar el pipeline.
**Por qué:** todo lo que viene después de extract lee de bronze, no de la API, así que se puede avanzar sin red. El endpoint es histórico: cuando la API vuelva, los días faltantes se recuperan corriendo extract por fecha, sin cambiar código.
**Pendiente:** reemplazar la muestra por datos reales y completar los días con backfill.
**Reemplazada por 010.**

## 007 · Carga a Redshift con DELETE + INSERT por día (2026-12-13)
**Decisión:** `load.py` crea las tablas `raw_stations` y `raw_prices` si no existen y, para cada fecha, borra las filas de ese día e inserta las de silver con `pandas.to_sql` (de a 1000 filas por INSERT), todo en una sola transacción.(raw_ en Redshift es la copia de silver; las capas stg_, dim_/fact_ y mart_ las construye dbt.)
**Por qué:** no hay S3 para usar `COPY`, así que se inserta desde Python. Borrar e insertar el día hace que re-correr una fecha no duplique filas (Redshift no tiene `ON CONFLICT`). La transacción evita quedar con el día borrado si el INSERT falla.
**Actualizada por 010:** desde el cambio de fuente, las tablas son `raw_stations` (columnas de estación de calidad del aire) y `raw_measurements` (`day, station_id, pollutant, pollutant_code, unit, hour, value`). Las tablas de carburantes (`raw_prices` y la `raw_stations` vieja) se borraron a mano en Redshift porque solo tenían datos de prueba y `CREATE TABLE IF NOT EXISTS` no cambia las columnas de una tabla que ya existe.

## 008 · Airflow en Docker con imagen propia (2026-12-14)
**Decisión:** `docker compose up` levanta Airflow 3.4 con LocalExecutor (Postgres de metadatos, api-server, scheduler y dag-processor). La imagen se construye con un `Dockerfile` que parte de `apache/airflow:3.4.0` e instala el paquete `carburantes`. Las credenciales llegan por `env_file: .env`, y `./data` se monta en `/opt/airflow/data`.
**Por qué:** los DAGs importan las funciones de `src/carburantes/` (ya testeadas) en lugar de tener la lógica adentro. Instalar el paquete junto con `apache-airflow==3.4.0` evita que pip actualice librerías de Airflow. Por eso los mínimos de versión del `pyproject.toml` se bajaron a lo que trae la imagen (SQLAlchemy 2.0, pandas 3.1, pyarrow 25).

## 009 · DAG diario delgado (2026-12-14)
**Decisión:** `dags/carburantes_diario.py` corre `extract → transform → load` una vez por día (6:00 UTC), y cada tarea llama a `run_day` del módulo correspondiente. El día a procesar es `data_interval_start` (con `CronDataIntervalTimetable`). Todas las tareas tienen 2 reintentos cada 10 minutos. Un 4xx o una respuesta inválida lanzan `AirflowFailException`, que falla sin reintentar. Si el día ya está en bronze, extract no vuelve a pedirlo.
**Por qué:** la lógica queda en `src/` con tests y el DAG solo ordena. Un 5xx o un corte puede arreglarse solo; un 4xx no. El histórico de un día pasado no cambia, así que no hace falta descargarlo dos veces. Los días pasados se recuperan con `airflow backfill create`.

## 010 · Cambio de fuente: calidad del aire de Cataluña (2026-12-15)
**Contexto:** la API de carburantes responde 503 desde el 10/12/2026 (ver 006).
**Decisión:** se reemplaza por la API de calidad del aire de Cataluña (dataset `tasf-thgu` del portal de datos abiertos, Socrata, sin key). El último estado con carburantes queda en el tag `v0.1-carburantes`. El repo pasa a llamarse `dea-air-quality` y el paquete `air_quality`. El renombre va en un PR propio, sin cambios de comportamiento.
**Por qué:** es la fuente que menos cambia el código: un GET por día, JSON, sin key, con histórico desde 1991 para backfill, y con la misma forma de respuesta (una lista de registros con atributos y columnas de valores para despivotar). Se probó en Postman: 404 filas por día (estación × contaminante, con 24 columnas horarias), 75 estaciones y 11 contaminantes. Un día todavía no publicado devuelve `[]` y una fecha inválida, `400`.
**Actualizada por 013**

## 011 · Extract y validación de calidad del aire (2026-12-15)
**Decisión:** `fetch_day` pide `GET {BASE_URL}/tasf-thgu.json` con `params={"data": "YYYY-MM-DDT00:00:00", "$limit": "5000"}` y guarda la respuesta tal cual en `bronze/air_quality/fecha=YYYY-MM-DD/response.json`. `validate_response` revisa, en orden: que la respuesta sea una lista, que no esté vacía, un mínimo de 300 filas, que todas las filas sean del día pedido (`data[:10]`) y que no se repita el par (`codi_eoi`, `contaminant`). Una lista vacía lanza `DataNotReadyError`; las demás reglas lanzan `InvalidResponseError`. Los reintentos no cambian (ver 003).
**Por qué:** la API devuelve `200` con `[]` cuando el día todavía no se publicó. Eso se arregla esperando, así que es un error aparte que sí se reintenta. Una fecha mal formada da `400` y falla sin reintentar. Un día completo trae ~404 filas (1/12/2026), así que 300 detecta respuestas incompletas. `$limit` hace falta porque Socrata corta en 1000 filas por defecto.

## 012 · Silver de calidad del aire (2026-12-15)
**Decisión:** `transform.py` lee el JSON de bronze y escribe dos tablas Parquet:
- `silver/stations`: una fila por estación. La API trae una fila por estación y contaminante, así que se quitan los duplicados por `station_id`.
- `silver/measurements`: formato largo, una fila por estación, contaminante y hora con dato, con las columnas `day, station_id, pollutant, pollutant_code, unit, hour, value`.

Las horas sin medición se descartan. `ug/m3` se normaliza a `µg/m3`. `hour` va de 1 a 24 (`h01` = de 00:00 a 01:00). Los IDs quedan como texto. Se sobrescribe la partición del día.
**Por qué:** igual que en 005, el formato largo evita 24 columnas y simplifica las preguntas de gold (perfil horario, horas por encima del límite). Cuando una hora no tiene medición, la API directamente no manda la clave: no hay nada que imputar (el 1/12 faltaron 570 de 9.696 valores). La API escribe la misma unidad de dos formas, y sin normalizar los contaminantes quedarían partidos en dos grupos.

## 013 · DAG con atraso de publicación (2026-12-15)
**Decisión:** el DAG pasa a llamarse `air_quality_daily` (`dags/air_quality_daily.py`). Cada corrida procesa el día `data_interval_start - 4 días` (`LAG_DAYS = 4`). Si el día todavía no está publicado, `DataNotReadyError` no se convierte en `AirflowFailException`: la tarea falla normal y Airflow la reintenta (2 veces, cada 10 minutos). Un 4xx o una `InvalidResponseError` siguen fallando sin reintentar.
**Por qué:** la API publica con unos 3 días de atraso (el 14/12 el último día disponible era el 11/12), así que 4 deja un día de margen. Pedir un día no publicado devuelve `[]` y no un error HTTP: sin el atraso, la mayoría de las corridas fallarían.

## 014 · Profiling de raw en un notebook (2026-12-15)
**Decisión:** `notebooks/01_profiling.ipynb` perfila `raw_measurements` y `raw_stations` del 1/10 al 9/12/2026 y se commitea con sus salidas. `ipykernel`, `python-dotenv` y `matplotlib` van como dependencias de desarrollo.
**Por qué:** las reglas de dbt (tests, snapshot, seeds) salen de datos medidos y no de supuestos. Se lee raw porque es lo que va a modelar dbt. El notebook no forma parte del pipeline: ni Airflow ni la imagen de Docker lo necesitan.

## 015 · Filas repetidas en la respuesta de la API (2026-12-16)
**Decisión:** `validate_response` acepta un par (codi_eoi, contaminant) repetido si todas las copias tienen los mismos valores de `h01` a `h24`, y lo registra con un warning. Si los valores difieren, el día falla con `InvalidResponseError`. Bronze guarda la respuesta tal cual, y `to_measurements` deja una sola fila por estación, contaminante y hora. `to_stations` ya se quedaba con la primera aparición de cada estación.
**Por qué:** de enero a marzo de 2026 la API manda dos veces la estación Barcelona (Navas) con sus 8 contaminantes. Las dos copias tienen los mismos valores horarios y solo difieren en las coordenadas y en cómo se escribe la unidad del O3 (`notebooks/02_duplicated_stations.ipynb`). Una copia idéntica no agrega información, y rechazarla tiraba días enteros de datos válidos. Si las copias difieren, no hay forma de saber cuál es la correcta. El caso también muestra que las coordenadas de una estación pueden cambiar sin que cambie la estación, por eso latitud y longitud no entran en `check_cols` del SCD2.

## 016 · Proyecto dbt en el schema propio (2026-12-16)
**Decisión:** el proyecto dbt vive en dbt/ y se corre con dbt-core 1.12.8 y dbt-redshift 1.11.2, instalados en un venv aparte dentro de la imagen (`/opt/dbt_venv`). profiles.yml está en el repo y toma la conexión de las variables REDSHIFT_* del .env. Todo va al schema propio (generate_schema_name) y las capas se distinguen por prefijo (stg_, int_, dim_/fct_, mart_). Hay dos targets: dev, el default, agrega el prefijo dev_ a cada tabla (`generate_alias_name`), y prod solo se usa desde Airflow. Las tablas raw se declaran como source raw, con el schema entre comillas, y source() se usa solo en staging. Cualquier warning de deprecación corta la ejecución. Un servicio dbt de docker compose (perfil cli) permite correr dbt sin instalarlo en la máquina.
**Por qué:** dbt y Airflow piden versiones distintas de las mismas librerías, y en venvs separados no se pisan. El usuario no tiene permiso para CREATE SCHEMA (ver Warehouse): sin las macros, dbt intentaría crear un schema por capa, y no habría dónde aislar las pruebas de dev. El prefijo dev_ cumple ese aislamiento dentro del mismo schema. El nombre del schema empieza con un número, y sin comillas Redshift da error de sintaxis. Sin deprecaciones, el proyecto queda listo para migrar a dbt v2.

## 017 · Copias de una estación con valores distintos (2026-12-16)
**Decisión:** un par (codi_eoi, contaminant) repetido ya no hace fallar el día. `validate_response` lo registra con un warning (las filas sin ninguna hora no cuentan) y bronze guarda la respuesta tal cual. `to_measurements` resuelve hora por hora: si las copias coinciden, o solo una trae dato, queda una medición; si dan valores distintos para la misma hora, esa hora se descarta con un warning. Reemplaza la parte de 015 que hacía fallar el día ante valores distintos.
**Por qué:** en marzo de 2026 la API cambia cómo manda Barcelona (Navas) para NO, NO2 y NOX. El 9/3 vienen dos copias de 24 horas, el 10/3 dos copias parciales y distintas (22 y 12 horas) y del 11/3 al 30/3 una copia completa y otra sin ninguna hora (verificado desde el contenedor con `fetch_day`). Hacer fallar el día tiraba las ~400 filas de las 75 estaciones por un conflicto en 3 series de una sola estación. Descartar solo las horas en conflicto pierde lo mínimo y no inventa datos: cuando dos copias no coinciden no hay forma de saber cuál es la correcta.
**Pendiente (resuelto en 019):** del 11/3 en adelante la copia con datos trae las coordenadas sin punto decimal (`"latitud": "4141591"`). Hay que revisar qué coordenadas llegan a silver y agregar un test de rango de latitud y longitud en dbt.

## 018 · Filas sin contaminante (2026-12-16)
**Decisión:** antes de armar silver, `transform.run_day` descarta las filas a las que les falta `codi_eoi`, `contaminant` o `magnitud`, y lo registra con un warning. Bronze guarda la respuesta tal cual.
**Por qué:** del 23/3 al 25/3/2026 la API manda entre 8 y 17 filas por día sin `contaminant`, `nom_estacio` ni `unitats`, y con latitud y longitud en 0 (estaciones 08019060 y 08019806). `to_measurements` fallaba con `KeyError`. Se podría deducir el contaminante desde `magnitud`, pero la fila tampoco trae unidad ni ubicación válida: es más seguro descartarla que inventar los datos que faltan. Si el problema crece, el warning y el conteo de filas en dbt lo van a mostrar.


## 019 · Staging como vistas y seeds de referencia (2026-12-16)
**Decisión:** cada tabla raw tiene un modelo de staging (`stg_measurements`, `stg_stations`) materializado como vista, que solo renombra, tipa y arma una clave de una columna (`measurement_id`, `station_day_id`) con `unique` y `not_null`. Latitud y longitud se validan con un test genérico propio (`value_between`) contra una caja alrededor de Cataluña. Los límites por contaminante (`pollutant_limits`) y las estaciones del polo petroquímico (`station_groups`: industriales de la comarca Tarragonès) son seeds.
- Cambio en transform + test: las coordenadas de la estación se toman de `geocoded_column`, y `latitud`/`longitud` quedan como respaldo.

**Por qué:** staging es la única capa que lee `source()` y el resto del proyecto parte de nombres y tipos limpios. Como vista no duplica datos y siempre refleja raw. La clave concatenada permite testear la unicidad sin paquetes externos. Los límites y los grupos son datos de referencia que no vienen de la API: en un CSV versionado se cambian sin tocar SQL.
- La API mandó `latitud` y `longitud` sin punto decimal en todas las estaciones el 11/12/2026, y en Barcelona (Navas) en 9 días de febrero y marzo. No se puede reconstruir con una regla fija, porque la cantidad de dígitos varía. `geocoded_column` trae los mismos valores como números. Lo detectó el test de rango de dbt.

# 020 · Snapshot SCD2 de estaciones (2026-12-16)
**Decisión:** la historia de las estaciones se guarda en el snapshot snap_stations con estrategia check sobre station_type, area_type, station_name y municipality, y updated_at: measurement_date. Lee int_stations_latest (efímero), que deja la fila del día más reciente de cada estación. Una estación que deja de informar conserva su versión vigente (hard_deletes: ignore). Se testea dbt_scd_id único y que cada estación tenga una sola versión vigente. 
**Por qué:** la API no trae una fecha de modificación por estación, así que dbt tiene que comparar columnas. Las 4 elegidas son las que usan las preguntas y los reportes; las coordenadas quedan afuera para no abrir versiones por ajustes de decimales. updated_at hace que cada versión empiece el día que la API informó el cambio y no el día que corrió dbt, la misma fecha de negocio que los hechos. El snapshot solo ve el estado al correr: no reconstruye el backfill, pero el profiling (decisión 014) mostró que ningún atributo cambió del 1/10 al 9/12.

## 021 · Esquema estrella con hecho incremental por día (2026-12-16)
**Decisión:** el gold se modela como esquema estrella. El hecho fct_measurement_hourly tiene una fila por estación, contaminante, día y hora, y es incremental con delete+insert y unique_key = measurement_date: cada corrida reemplaza los días desde el último cargado menos lookback_days (3). Las dimensiones son tablas: dim_station (una fila por versión del snapshot, con la primera versión extendida a 1900-01-01 y la vigente a 9999-12-31, y coordenadas actuales), dim_pollutant (seed pollutant_limits), dim_geography (municipio, comarca y provincia) y dim_date (calendario de dbt.date_spine). El hecho se une a la versión de la estación vigente el día de la medición y guarda también municipality_id para que la geografía cuelgue directo del hecho. Un test singular compara las filas por día del hecho con las de staging. 
**Por qué:** el grano más fino de la API permite responder todas las preguntas agregando en los marts. Reemplazar días enteros sigue la misma regla de idempotencia que el load (DELETE + INSERT por día): un día recargado no se duplica ni deja filas viejas, y no se reprocesa toda la historia en cada corrida. Extender las versiones evita nulos en el join y deja sin estación a ninguna medición anterior al snapshot, porque el profiling (decisión 014) mostró que ningún atributo cambió en el backfill. Los límites quedan fuera del hecho para que un cambio en el seed no obligue a reprocesarlo.

## 022 · Un mart por pregunta del gold (2026-12-16)

**Decisión:** cada pregunta del gold tiene su tabla en models/marts, materializada como table y calculada solo desde el hecho y las dimensiones: mart_exceedances_monthly (horas con value > hourly_limit por estación, contaminante con límite horario y mes), mart_hourly_profile (promedio por contaminante, tipo de estación, día hábil o fin de semana y hora, con la hora pico marcada), mart_county_monthly (promedio por comarca, contaminante y mes, ranking y variación contra el mes anterior) y mart_petrochemical_vs_rest (polo petroquímico y resto lado a lado por contaminante y mes). El reporte por estación usa la versión vigente de la estación; el perfil horario y la comparación del polo usan la versión del día de la medición. Cada mart tiene un test del grano (unique_combination, genérico propio) y un test singular compara las horas del mart de superaciones con las del hecho. Las consultas que responden cada pregunta quedan en dbt/analyses/, con el resultado en un comentario. 
**Por qué:** los marts son chicos (cientos de filas) y se reconstruyen enteros en segundos, así que un cambio en los límites del seed se refleja en el próximo build sin reprocesar el hecho. Agrupar por tipo y grupo de la versión del día es lo que le da sentido al SCD2: una medición cuenta con la clasificación que tenía la estación cuando se midió. En el reporte por estación, en cambio, interesa una fila por estación con su nombre actual. Los promedios son sobre horas medidas, y days_measured deja a la vista los meses incompletos. Las analyses usan ref(), así que se versionan con el proyecto y corren igual en dev y en prod, sin escribir el schema ni el prefijo.


## 023 · dbt build en una sola tarea del DAG (2026-12-17)
**Decisión:** el DAG air_quality_daily termina con una tarea dbt_build (BashOperator) después de load_day, que corre dbt build --target prod con el dbt del venv de la imagen. No recibe la fecha del run: el hecho decide qué días reprocesar con lookback_days. La tarea no se reintenta (retries=0), tiene un timeout de 30 minutos y deja target/ y logs/ de prod en /tmp del contenedor.
**Por qué:** dbt build ya recorre el grafo en orden (seeds, staging, snapshot, dimensiones, hecho, marts) y corre los tests de cada nodo antes de construir lo que depende de él, así que partirlo en tareas de Airflow repetiría ese orden a mano. Si un test falla, dbt saltea lo que viene después y sale con código 1: la tarea falla y prod se queda con los datos del día anterior. Cosmos daría una tarea por modelo, pero suma una dependencia y decenas de tareas para un proyecto de 14 modelos. Un test o un SQL que falla no se arregla solo, así que reintentar solo demora el aviso; como el build es idempotente, después de corregir se hace Clear. Con los archivos de prod fuera de la carpeta montada, el DAG no pisa el target/ de dev. raw_stations tiene todo 2026 y ninguna estación presenta más de una combinación de tipo, zona, nombre y municipio, así que extender la primera versión hacia atrás (decisión 021) vale para el año entero y no solo para el período del profiling (decisión 014).
