"""Tests de validate_response: uno por regla, sin red."""

from datetime import date
from typing import Any

import pytest

from air_quality.errors import InvalidResponseError
from air_quality.extract import validate_response

DAY = date(2026, 12, 1)


def make_response(n: int = 3, fecha: str = "01/12/2026 0:00:00") -> dict[str, Any]:
    """Arma una respuesta válida y chica; cada test rompe una sola cosa."""
    return {
        "Fecha": fecha,
        "ResultadoConsulta": "OK",
        "ListaEESSPrecio": [{"IDEESS": str(i)} for i in range(n)],
    }


def test_valid_response_does_not_raise() -> None:
    validate_response(make_response(), DAY, min_stations=3)


def test_result_not_ok_raises() -> None:
    data = make_response()
    data["ResultadoConsulta"] = "Error en la consulta"
    with pytest.raises(InvalidResponseError, match="Error en la consulta"):
        validate_response(data, DAY, min_stations=1)


def test_missing_station_list_raises() -> None:
    data = make_response()
    del data["ListaEESSPrecio"]
    with pytest.raises(InvalidResponseError, match="ListaEESSPrecio"):
        validate_response(data, DAY, min_stations=1)


def test_too_few_stations_raises() -> None:
    with pytest.raises(InvalidResponseError, match="Too few stations"):
        validate_response(make_response(n=2), DAY, min_stations=3)


def test_different_date_raises() -> None:
    data = make_response(fecha="02/12/2026 0:00:00")
    with pytest.raises(InvalidResponseError, match="does not match"):
        validate_response(data, DAY, min_stations=1)


def test_duplicated_station_id_raises() -> None:
    data = make_response()
    data["ListaEESSPrecio"].append({"IDEESS": "0"})
    with pytest.raises(InvalidResponseError, match="Duplicated IDEESS"):
        validate_response(data, DAY, min_stations=1)
