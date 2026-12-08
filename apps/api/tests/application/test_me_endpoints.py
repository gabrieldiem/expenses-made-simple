"""The profile, download my data, and deleting the account."""

from tests.application.helpers import add_purchase


async def test_the_profile_changes_and_the_main_currency_must_exist(client, me):
    changed = await client.patch(
        "/api/me", json={"main_currency": "USD", "language": "es", "banks": " Visa "}
    )
    assert (
        changed.json()["main_currency"],
        changed.json()["language"],
        changed.json()["banks"],
    ) == ("USD", "es", "Visa")
    bad = await client.patch("/api/me", json={"main_currency": "JPY"})
    assert bad.status_code == 422


async def test_numbers_default_to_argentina_and_can_switch(client, me):
    assert me["number_format"] == "es-AR"
    changed = await client.patch("/api/me", json={"number_format": "en-US"})
    assert changed.json()["number_format"] == "en-US"
    assert (await client.patch("/api/me", json={"number_format": "fr-FR"})).status_code == 422


async def test_export_has_a_format_and_version_and_a_csv_of_purchases(client, me, mid_december):
    await add_purchase(client, note="weekly shop")
    data = (await client.get("/api/me/export")).json()
    assert (data["format"], data["version"]) == ("expense-simple-export", 1)
    assert data["transactions"][0]["note"] == "weekly shop"
    csv = await client.get("/api/me/export?format=csv")
    assert csv.headers["content-type"].startswith("text/csv")
    assert csv.text.splitlines()[1].startswith("2026-12-10,Coto,,groceries,ARS,10000.00")


async def test_deleting_the_account_needs_the_email_and_removes_everything(
    client, me, mid_december
):
    await add_purchase(client)
    wrong = await client.request("DELETE", "/api/me", json={"confirm_email": "nope@example.com"})
    assert wrong.status_code == 422
    done = await client.request("DELETE", "/api/me", json={"confirm_email": "Gabi@example.com"})
    assert done.status_code == 204
    assert (await client.get("/api/me")).status_code == 401
    again = await client.post("/api/auth/dev-login", json={"email": "gabi@example.com"})
    assert again.json()["id"] != me["id"]
    assert (await client.get("/api/transactions?month=2026-12")).json()["items"] == []
