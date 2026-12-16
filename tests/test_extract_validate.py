"""Tests de validate_response: uno por regla, sin red."""

from datetime import date
from typing import Any

import pytest

from air_quality.errors import DataNotReadyError, InvalidResponseError
from air_quality.extract import validate_response

DAY = date(2026, 12, 1)


def make_response(n: int = 3, data: str = "2026-12-01T00:00:00.000") -> list[dict[str, Any]]:
    """Arma una respuesta válida y chica; cada test rompe una sola cosa."""
    return [{"codi_eoi": str(i), "contaminant": "NO2", "data": data} for i in range(n)]


def test_valid_response_does_not_raise() -> None:
    validate_response(make_response(), DAY, min_rows=3)


def test_not_a_list_raises() -> None:
    with pytest.raises(InvalidResponseError, match="not a list"):
        validate_response({"message": "error"}, DAY, min_rows=1)


def test_empty_list_means_not_published_yet() -> None:
    with pytest.raises(DataNotReadyError):
        validate_response([], DAY, min_rows=1)


def test_too_few_rows_raises() -> None:
    with pytest.raises(InvalidResponseError, match="Too few rows"):
        validate_response(make_response(n=2), DAY, min_rows=3)


def test_different_date_raises() -> None:
    data = make_response(data="2026-12-02T00:00:00.000")
    with pytest.raises(InvalidResponseError, match="do not match"):
        validate_response(data, DAY, min_rows=1)


def test_duplicated_rows_with_same_values_are_accepted() -> None:
    # Caso: Barcelona (Navas)
    data = make_response()
    data[0]["h01"] = "32"
    data.append(
        {"codi_eoi": "0", "contaminant": "NO2", "data": "2026-12-01T00:00:00.000", "h01": "32"}
    )
    validate_response(data, DAY, min_rows=1)  # no lanza


def test_duplicated_rows_with_different_values_raise() -> None:
    data = make_response()
    data[0]["h01"] = "32"
    data.append(
        {"codi_eoi": "0", "contaminant": "NO2", "data": "2026-12-01T00:00:00.000", "h01": "40"}
    )
    with pytest.raises(InvalidResponseError, match="different values"):
        validate_response(data, DAY, min_rows=1)


def test_same_station_other_pollutant_is_ok() -> None:
    data = make_response()
    data.append({"codi_eoi": "0", "contaminant": "O3", "data": "2026-12-01T00:00:00.000"})
    validate_response(data, DAY, min_rows=1)


def test_duplicated_row_without_hours_is_ignored() -> None:
    # Caso: Barcelona (Navas) desde el 14/3/2026, una copia viene sin ninguna hora
    data = make_response()
    data[0]["h01"] = "43"
    data.append({"codi_eoi": "0", "contaminant": "NO2", "data": "2026-12-01T00:00:00.000"})
    validate_response(data, DAY, min_rows=1)  # no lanza


def test_two_rows_with_hours_and_different_values_still_raise() -> None:
    data = make_response()
    data[0]["h01"] = "43"
    data.append(
        {"codi_eoi": "0", "contaminant": "NO2", "data": "2026-12-01T00:00:00.000", "h02": "50"}
    )
    with pytest.raises(InvalidResponseError, match="different values"):
        validate_response(data, DAY, min_rows=1)
