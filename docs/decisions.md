# Decisiones de diseño

## 001 · Idioma del proyecto (2026-12-10)
**Decisión:** código en inglés; docstrings, comentarios y documentación en español. Los datos de la fuente conservan sus nombres originales en las capas crudas.
**Por qué:** el código en inglés es el estándar de la industria; el equipo docente lee en español.

## 002 · Validación de la respuesta de la API (2026-12-10)
**Decisión:** `validate_response` revisa, en orden: `ResultadoConsulta == "OK"`, que exista la lista, un mínimo de 10.000 estaciones, la fecha y que no haya `IDEESS` repetidos.
**Por qué:** la API puede devolver 200 con una lista vacía, así que el status HTTP no alcanza. Un día completo trae entre ~11.300 y ~11.550 estaciones (noviembre de 2026).
**Alternativas descartadas:** confiar solo en el status HTTP.

## 003 · Reintentos y guardado en bronze (2026-12-13)
**Decisión:** `fetch_hist` reintenta hasta 3 veces (esperas de 2 s y 4 s) solo ante timeout, falta de conexión o error 5xx. Un 4xx falla enseguida. La respuesta se guarda tal cual en `bronze/hist/fecha=YYYY-MM-DD/response.json`, sobrescribiendo.
**Por qué:** un 5xx o un corte de red pueden arreglarse solos; un 4xx es un pedido mal hecho y reintentarlo no cambia nada. Sobrescribir hace que re-correr un día no duplique datos.

## 004 · Redshift compartido, un solo schema (2026-12-13)
**Decisión:** conexión con SQLAlchemy + psycopg2, credenciales solo por variables de entorno. Las capas se separan con prefijos de tabla (`raw_`, `dim_`/`fact_`, `mart_`) dentro del schema propio.
**Por qué:** el cluster de la cátedra no da permiso para crear schemas. Redshift habla el protocolo de PostgreSQL, así que alcanza con el driver estándar.