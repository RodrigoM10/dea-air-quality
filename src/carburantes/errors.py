"""Excepciones del paquete carburantes."""


class CarburantesError(Exception):
    """Clase base de todos los errores del paquete."""


class InvalidResponseError(CarburantesError):
    """La API respondió, pero el contenido no es confiable para guardarlo."""


class ApiUnavailableError(CarburantesError):
    """La API no respondió bien después de todos los intentos."""
