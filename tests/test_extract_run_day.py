"""Test de run_day: si el día ya está en bronze, no se llama a la API."""

from datetime import date
from pathlib import Path

import pytest

from air_quality import extract


def test_run_day_skips_existing_day(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    day = date(2026, 11, 20)
    folder = tmp_path / "bronze" / "air_quality" / "fecha=2026-11-20"
    folder.mkdir(parents=True)
    (folder / "response.json").write_text("{}", encoding="utf-8")

    def fail_if_called(day: date) -> None:
        raise AssertionError("no debería llamar a la API")

    monkeypatch.setattr(extract, "fetch_day", fail_if_called)
    extract.run_day(day, tmp_path)  # no lanza: no llamó a fetch_day
