"""Valores fijos de la API de precios de carburantes de España."""

BASE_URL = "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes"
HIST_ENDPOINT = "EstacionesTerrestresHist"

HEADERS = {"Accept": "application/json"}
TIMEOUT = 120

# Un día completo trae entre ~11.300 y ~11.550 estaciones (muestras de nov/dic 2026).
# 10.000 detecta respuestas incompletas sin falsas alarmas en días normales.
MIN_STATIONS = 10_000

