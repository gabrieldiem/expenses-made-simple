"""Settings: settings.json loading, env overrides and fail-fast validation."""

import base64
import json

import pytest

from settings import Settings


def test_settings_json_values_are_loaded_and_env_overrides_them_with_their_type(monkeypatch):
    loaded = Settings()
    assert loaded.ai_ask_below == 90
    assert loaded.currencies == ("ARS", "USD", "EUR", "BRL")
    monkeypatch.setenv("AI_ASK_BELOW", "80")
    monkeypatch.setenv("MONEY_CURRENCIES", "ARS,USD")
    loaded = Settings()
    assert loaded.ai_ask_below == 80
    assert loaded.currencies == ("ARS", "USD")


def test_unknown_settings_json_key_is_warned(tmp_path, caplog):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"ai": {"ask_below": 70, "typo": 1}}))
    loaded = Settings()
    loaded._load_from_json(path)  # pylint: disable=protected-access
    assert loaded.ai_ask_below == 70
    assert "ai_typo" in caplog.text


def test_production_needs_long_distinct_secrets_and_no_dev_login(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEV_LOGIN_ENABLED", "false")
    monkeypatch.setenv("SESSION_SECRET", "s" * 32)
    monkeypatch.setenv("ENCRYPTION_SECRET", "short")
    with pytest.raises(ValueError, match="32"):
        Settings()
    monkeypatch.setenv("ENCRYPTION_SECRET", "s" * 32)
    with pytest.raises(ValueError, match="differ"):
        Settings()
    monkeypatch.setenv("ENCRYPTION_SECRET", "e" * 32)
    monkeypatch.setenv("DEV_LOGIN_ENABLED", "true")
    with pytest.raises(ValueError, match="DEV_LOGIN_ENABLED"):
        Settings()


def test_currencies_must_include_the_dollar_and_the_default(monkeypatch):
    monkeypatch.setenv("MONEY_CURRENCIES", "ARS,EUR")
    with pytest.raises(ValueError, match="USD"):
        Settings()
    monkeypatch.setenv("MONEY_CURRENCIES", "USD,EUR")
    with pytest.raises(ValueError, match="default_currency"):
        Settings()


def test_the_time_zone_must_exist(monkeypatch):
    monkeypatch.setenv("CALENDAR_TIME_ZONE", "Mars/Olympus")
    with pytest.raises(ValueError, match="time zone"):
        Settings()


def test_sign_up_is_open_without_an_allow_list_and_closed_to_others_with_one(monkeypatch):
    assert Settings().may_sign_up("anyone@example.com")
    monkeypatch.setenv("ALLOWED_EMAILS", " Me@Example.com , ")
    loaded = Settings()
    assert loaded.may_sign_up("me@example.com")
    assert not loaded.may_sign_up("someone@example.com")


def test_database_url_escapes_credentials(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss/word")
    assert ":p%40ss%2Fword@" in Settings().database_url


def test_the_provider_must_be_one_the_catalog_offers(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    with pytest.raises(ValueError, match="ai.provider"):
        Settings()


def test_bedrock_needs_a_real_region(monkeypatch):
    monkeypatch.setenv("BEDROCK_REGION", "https://evil.example")
    with pytest.raises(ValueError, match="BEDROCK_REGION"):
        Settings()


def test_true_false_settings_take_env_overrides(monkeypatch):
    monkeypatch.setenv("AI_REQUIRE_ZDR", "false")
    assert Settings().ai_require_zdr is False


def test_google_cloud_needs_a_project_and_a_served_location(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "vertex")
    with pytest.raises(ValueError, match="VERTEX_PROJECT_ID"):
        Settings()
    monkeypatch.setenv("VERTEX_PROJECT_ID", "expenses-made-simple")
    monkeypatch.setenv("VERTEX_LOCATION", "us-east1")
    with pytest.raises(ValueError, match="VERTEX_LOCATION"):
        Settings()


def test_google_credentials_are_read_from_json_or_base64_and_never_echoed(monkeypatch):
    info = '{"type": "service_account", "private_key": "-----SECRET-----"}'
    monkeypatch.setenv("GOOGLE_CREDENTIALS_JSON", info)
    assert Settings().google_credentials == {
        "type": "service_account",
        "private_key": "-----SECRET-----",
    }
    monkeypatch.setenv("GOOGLE_CREDENTIALS_JSON", base64.b64encode(info.encode()).decode())
    assert Settings().google_credentials["type"] == "service_account"
    monkeypatch.setenv("GOOGLE_CREDENTIALS_JSON", "not-base64-SECRET!")
    with pytest.raises(ValueError, match="GOOGLE_CREDENTIALS_JSON") as error:
        Settings()
    assert "SECRET" not in str(error.value)
