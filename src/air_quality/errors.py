"""Excepciones del paquete air_quality."""


class AirQualityError(Exception):
    """Clase base de todos los errores del paquete."""


class InvalidResponseError(AirQualityError):
    """La API respondió, pero el contenido no es confiable para guardarlo."""


class ApiUnavailableError(AirQualityError):
    """La API no respondió bien después de todos los intentos."""


class DataNotReadyError(AirQualityError):
    """La API respondió bien, pero el día todavía no está publicado (lista vacía)."""
