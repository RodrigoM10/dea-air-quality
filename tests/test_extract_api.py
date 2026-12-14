"""Tests de fetch_day y save_raw, sin red: se reemplaza requests.get por una función falsa."""

from datetime import date
from pathlib import Path
from typing import Any

import pytest
import requests

from air_quality.extract import fetch_day, save_raw

DAY = date(2026, 12, 1)
VALID = [{"codi_eoi": "43123005", "contaminant": "NO", "data": "2026-12-01T00:00:00.000"}]


class FakeResponse:
    """Imita lo poco que fetch_day usa de una respuesta real de requests."""

    def __init__(self, status_code: int, data: Any = None) -> None:
        self.status_code = status_code
        self.data = data

    def json(self) -> Any:
        return self.data

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"status {self.status_code}")


def use_fake_api(
    monkeypatch: pytest.MonkeyPatch, responses: list[FakeResponse]
) -> list[dict[str, Any]]:
    """Hace que requests.get devuelva estas respuestas en orden. Devuelve lo que se pidió."""
    calls: list[dict[str, Any]] = []

    def fake_get(url: str, **kwargs: Any) -> FakeResponse:
        calls.append({"url": url, **kwargs})
        return responses[len(calls) - 1]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr("time.sleep", lambda seconds: None)  # que los reintentos no esperen
    return calls


def test_success_returns_data(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = use_fake_api(monkeypatch, [FakeResponse(200, VALID)])
    assert fetch_day(DAY) == VALID
    assert calls[0]["url"].endswith("/tasf-thgu.json")
    assert calls[0]["params"]["data"] == "2026-12-01T00:00:00"  # la API pide la fecha en ISO


def test_server_error_retries_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = use_fake_api(monkeypatch, [FakeResponse(503), FakeResponse(200, VALID)])
    assert fetch_day(DAY) == VALID
    assert len(calls) == 2


def test_client_error_does_not_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = use_fake_api(monkeypatch, [FakeResponse(400)])
    with pytest.raises(requests.HTTPError):
        fetch_day(DAY)
    assert len(calls) == 1


def test_save_raw_twice_leaves_the_same_file(tmp_path: Path) -> None:
    path = save_raw(VALID, DAY, tmp_path)
    first = path.read_bytes()
    save_raw(VALID, DAY, tmp_path)
    assert path == tmp_path / "bronze" / "air_quality" / "fecha=2026-12-01" / "response.json"
    assert path.read_bytes() == first
