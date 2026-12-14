"""Valores fijos de la API de calidad del aire de Cataluña (portal de datos abiertos, Socrata)."""

BASE_URL = "https://analisi.transparenciacatalunya.cat/resource"
DATASET = "tasf-thgu.json"  # id del dataset "Qualitat de l'aire als punts de mesurament automàtics"

TIMEOUT = 60

# Socrata devuelve como máximo 1000 filas si no se le pide otro límite.
# Un día trae ~400 filas (estación x contaminante), así que 5000 sobra.
ROW_LIMIT = 5000

# Un día completo trae ~404 filas (muestra del 1/12/2026).
# 300 detecta respuestas incompletas sin falsas alarmas en días normales.
MIN_ROWS = 300
