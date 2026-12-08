"""Helpers for HTTP-level tests."""


async def sign_in(http_client, email: str) -> dict:
    """Sign someone in on a given client."""
    response = await http_client.post("/api/auth/dev-login", json={"email": email})
    assert response.status_code == 200
    return response.json()


async def add_purchase(client, **overrides) -> dict:
    """Add a purchase by hand, with sensible defaults."""
    body = {
        "occurred_on": "2026-12-10",
        "amount_minor": 1_000_000,
        "currency": "ARS",
        "category": "groceries",
        "merchant_name": "Coto",
    }
    body.update(overrides)
    response = await client.post("/api/transactions", json=body)
    assert response.status_code == 201, response.text
    return response.json()
