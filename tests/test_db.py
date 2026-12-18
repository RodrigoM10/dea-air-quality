"""Tests de la configuración de la conexión (no se conectan a Redshift)."""

import pytest

from air_quality.db import get_engine

ENV = {
    "REDSHIFT_HOST": "example.redshift.amazonaws.com",
    "REDSHIFT_PORT": "5439",
    "REDSHIFT_DB": "pda",
    "REDSHIFT_USER": "user",
    "REDSHIFT_PASSWORD": "secret",
}


def test_engine_uses_env_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    engine = get_engine()
    assert engine.url.host == "example.redshift.amazonaws.com"
    assert engine.url.port == 5439
    assert engine.url.database == "pda"
    assert engine.url.query["sslmode"] == "require"


def test_missing_variable_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("REDSHIFT_HOST")
    with pytest.raises(KeyError, match="REDSHIFT_HOST"):
        get_engine()
