"""Tests de run_day: cache de bronze y descarga forzada (--force)."""

import json
from datetime import date
from pathlib import Path

import pytest

from air_quality import extract
from air_quality.errors import InvalidResponseError


def test_run_day_skips_existing_day(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    day = date(2026, 11, 20)
    folder = tmp_path / "bronze" / "air_quality" / "fecha=2026-11-20"
    folder.mkdir(parents=True)
    (folder / "response.json").write_text("{}", encoding="utf-8")

    def fail_if_called(day: date) -> None:
        raise AssertionError("no debería llamar a la API")

    monkeypatch.setattr(extract, "fetch_day", fail_if_called)
    extract.run_day(day, tmp_path)  # no lanza: no llamó a fetch_day


def test_run_day_force_downloads_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    day = date(2026, 11, 20)
    folder = tmp_path / "bronze" / "air_quality" / "fecha=2026-11-20"
    folder.mkdir(parents=True)
    path = folder / "response.json"
    path.write_text("[]", encoding="utf-8")
    new_data = [{"data": "2026-11-20T00:00:00", "valor": 1}]

    monkeypatch.setattr(extract, "fetch_day", lambda day: new_data)
    monkeypatch.setattr(extract, "validate_response", lambda data, day: None)
    extract.run_day(day, tmp_path, force=True)

    assert json.loads(path.read_text(encoding="utf-8")) == new_data


def test_run_day_force_keeps_old_file_if_invalid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    day = date(2026, 11, 20)
    folder = tmp_path / "bronze" / "air_quality" / "fecha=2026-11-20"
    folder.mkdir(parents=True)
    path = folder / "response.json"
    path.write_text('["viejo"]', encoding="utf-8")

    def invalid(data: object, day: date) -> None:
        raise InvalidResponseError("respuesta incompleta")

    monkeypatch.setattr(extract, "fetch_day", lambda day: [])
    monkeypatch.setattr(extract, "validate_response", invalid)
    with pytest.raises(InvalidResponseError):
        extract.run_day(day, tmp_path, force=True)

    assert path.read_text(encoding="utf-8") == '["viejo"]'
