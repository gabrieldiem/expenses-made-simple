"""Signing in and out, and who may create an account."""

import pytest

from settings import Settings


async def test_dev_login_creates_the_account_in_the_default_currency_then_signs_in_again(client):
    first = await client.post("/api/auth/dev-login", json={"email": "Gabi@Example.com"})
    assert first.status_code == 200
    assert first.json()["email"] == "gabi@example.com"
    assert first.json()["main_currency"] == "ARS"
    again = await client.post("/api/auth/dev-login", json={"email": "gabi@example.com"})
    assert again.json()["id"] == first.json()["id"]
    assert (await client.get("/api/me")).status_code == 200


async def test_without_a_session_every_private_route_says_not_authenticated(client):
    for path in ("/api/me", "/api/overview", "/api/transactions", "/api/merchants", "/api/ai"):
        response = await client.get(path)
        assert response.status_code == 401
        assert response.json() == {"detail": {"code": "not_authenticated"}}


async def test_log_out_ends_the_session(client):
    await client.post("/api/auth/dev-login", json={"email": "gabi@example.com"})
    assert (await client.post("/api/auth/logout")).status_code == 204
    assert (await client.get("/api/me")).status_code == 401


async def test_an_allow_list_closes_sign_up_to_everyone_else(client, monkeypatch):
    monkeypatch.setattr(Settings, "allowed_emails", frozenset({"me@example.com"}), raising=False)
    monkeypatch.setattr("dependencies.settings.allowed_emails", frozenset({"me@example.com"}))
    refused = await client.post("/api/auth/dev-login", json={"email": "stranger@example.com"})
    assert refused.status_code == 403
    assert refused.json()["detail"]["code"] == "sign_up_closed"
    assert (
        await client.post("/api/auth/dev-login", json={"email": "me@example.com"})
    ).status_code == 200


@pytest.mark.parametrize("enabled", [False])
async def test_dev_login_is_404_when_turned_off(client, monkeypatch, enabled):
    monkeypatch.setattr("dependencies.settings.dev_login_enabled", enabled)
    response = await client.post("/api/auth/dev-login", json={"email": "gabi@example.com"})
    assert response.status_code == 404
