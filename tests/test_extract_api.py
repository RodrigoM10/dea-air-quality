"""Tests de fetch_hist y save_raw, sin red: se reemplaza requests.get por una función falsa."""

from datetime import date
from pathlib import Path
from typing import Any

import pytest
import requests

from air_quality.extract import fetch_hist, save_raw

DAY = date(2026, 12, 1)
VALID = {"Fecha": "01/12/2026 0:00:00", "ResultadoConsulta": "OK", "ListaEESSPrecio": []}


class FakeResponse:
    """Imita lo poco que fetch_hist usa de una respuesta real de requests."""

    def __init__(self, status_code: int, data: dict[str, Any] | None = None) -> None:
        self.status_code = status_code
        self.data = data

    def json(self) -> dict[str, Any] | None:
        return self.data

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"status {self.status_code}")


def use_fake_api(monkeypatch: pytest.MonkeyPatch, responses: list[FakeResponse]) -> list[str]:
    """Hace que requests.get devuelva estas respuestas en orden. Devuelve las URLs pedidas."""
    calls: list[str] = []

    def fake_get(url: str, **kwargs: Any) -> FakeResponse:
        calls.append(url)
        return responses[len(calls) - 1]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr("time.sleep", lambda seconds: None)  # que los reintentos no esperen
    return calls


def test_success_returns_data(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = use_fake_api(monkeypatch, [FakeResponse(200, VALID)])
    assert fetch_hist(DAY) == VALID
    assert calls[0].endswith("/01-12-2026")  # la API pide la fecha como dd-mm-aaaa


def test_server_error_retries_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = use_fake_api(monkeypatch, [FakeResponse(503), FakeResponse(200, VALID)])
    assert fetch_hist(DAY) == VALID
    assert len(calls) == 2


def test_client_error_does_not_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = use_fake_api(monkeypatch, [FakeResponse(400)])
    with pytest.raises(requests.HTTPError):
        fetch_hist(DAY)
    assert len(calls) == 1


def test_save_raw_twice_leaves_the_same_file(tmp_path: Path) -> None:
    path = save_raw(VALID, DAY, tmp_path)
    first = path.read_bytes()
    save_raw(VALID, DAY, tmp_path)
    assert path == tmp_path / "bronze" / "hist" / "fecha=2026-12-01" / "response.json"
    assert path.read_bytes() == first
