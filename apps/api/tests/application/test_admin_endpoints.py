"""The backoffice: only ADMIN_EMAILS see it, everyone else gets a 404; it adds up the AI spend
of every person and every key without ever showing a key."""

from tests.application.helpers import sign_in

_TABLE = (
    "| Date | Description | Cur | Amount | Kind |\n|---|---|---|---|---|\n"
    "| 02/12/2026 | COTO | ARS | 1.000,00 | purchase |"
)


async def _import(http_client) -> None:
    response = await http_client.post(
        "/api/imports",
        content=b"img",
        headers={"Content-Type": "image/png", "X-File-Name": "t.png"},
    )
    assert response.status_code == 202


async def test_the_backoffice_is_a_404_for_everyone_but_admins(client, me, monkeypatch):
    assert (await client.get("/api/me")).json()["is_admin"] is False
    response = await client.get("/api/admin/usage")
    assert (response.status_code, response.json()) == (404, {"detail": {"code": "not_found"}})
    monkeypatch.setattr("dependencies.settings.admin_emails", frozenset({"gabi@example.com"}))
    assert (await client.get("/api/me")).json()["is_admin"] is True
    assert (await client.get("/api/admin/usage")).status_code == 200
    await client.post("/api/auth/logout")
    assert (await client.get("/api/admin/usage")).status_code == 401


async def test_the_backoffice_adds_up_spend_by_person_and_by_key(
    client, other_client, me, ai, mid_december, monkeypatch
):
    monkeypatch.setattr("dependencies.settings.admin_emails", frozenset({"gabi@example.com"}))
    monkeypatch.setattr("dependencies.settings.anthropic_api_key", "sk-ant-server-key-9876")
    monkeypatch.setattr("dependencies.settings.anthropic_key_has_zdr", True)
    ai.markdown = _TABLE
    ai.guesses = {"COTO": ("Coto", "groceries", 97, "A supermarket.")}
    await _import(client)  # Gabi's own key: reading, merchants, the assistant's first look
    await sign_in(other_client, "ana@example.com")
    await _import(other_client)  # Ana has no key: the server's pays
    await _import(other_client)

    response = await client.get("/api/admin/usage")
    usage = response.json()
    assert "sk-ant" not in response.text
    assert (usage["accounts"], usage["this_month"]["calls"], usage["all_time"]["calls"]) == (
        2,
        9,
        9,
    )
    assert [(p["label"], p["totals"]["calls"]) for p in usage["people"]] == [
        ("ana@example.com", 6),
        ("gabi@example.com", 3),
    ]
    keys = [(k["label"], k["source"], k["people"], k["totals"]["calls"]) for k in usage["keys"]]
    assert keys == [("9876", "server", 1, 6), ("abcd", "yours", 1, 3)]
    assert {k["id"] for k in usage["keys"]}.isdisjoint({"", "sk-ant-server-key-9876"})
    assert usage["by_job"]["reading"]["calls"] == 3 and usage["by_model"]["claude-haiku-5-5"]
    assert usage["months"][-1]["month"] == "2026-12" and len(usage["months"]) == 12
    assert usage["months"][-1]["by_job"]["assistant"]["calls"] == 3
    latest = usage["recent"][0]
    assert (latest["email"], latest["key_hint"], len(usage["recent"])) == (
        "ana@example.com",
        "9876",
        9,
    )
