"""Merchant memory: confirming a guess moves every purchase from that merchant."""

from tests.application.helpers import sign_in

TABLE = """| Date | Description | Cur | Amount |
|---|---|---|---|
| 04/12 | MERPAGO*4417QR | ARS | 3.000,00 |
| 09/12 | MERPAGO*4417QR | ARS | 5.000,00 |
"""


async def _import(client, ai):
    ai.markdown = TABLE
    ai.guesses = {"MERPAGO*4417QR": ("Corner kiosk", "groceries", 30, "Small QR payments.")}
    item = (
        await client.post("/api/imports", content=b"img", headers={"Content-Type": "image/jpeg"})
    ).json()
    await client.post(f"/api/imports/{item['id']}/add", json={})


async def test_confirming_files_every_purchase_and_leaves_the_queue(client, me, ai, mid_december):
    await _import(client, ai)
    memory = (await client.get("/api/merchants")).json()
    [waiting] = memory["review"]
    assert (waiting["status"], waiting["category"], waiting["purchases"], waiting["total"]) == (
        "unknown",
        "unsorted",
        2,
        800_000,
    )
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    assert {i["category"] for i in listed} == {"unsorted"} and {i["trust"] for i in listed} == {
        "review"
    }

    confirmed = await client.post(
        f"/api/merchants/{waiting['id']}/confirm",
        json={"name": "Kiosco Pepe", "category": "groceries"},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["merchant"]["trust"] == "you"
    assert (await client.get("/api/merchants")).json()["review"] == []
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    assert {(i["merchant"]["name"], i["category"], i["trust"]) for i in listed} == {
        ("Kiosco Pepe", "groceries", "you")
    }


async def test_a_lower_threshold_accepts_guesses_quietly(client, me, ai, mid_december):
    await _import(client, ai)
    await client.put(
        "/api/ai",
        json={
            "provider": "anthropic",
            "reading_model": "claude-haiku-5-5",
            "merchant_model": "claude-haiku-5-5",
            "ask_below": 20,
        },
    )
    memory = (await client.get("/api/merchants")).json()
    assert memory["ask_below"] == 20
    # Unknown stays unknown (filed as Unsorted) but no longer waits in the queue.
    assert memory["review"] == []


async def test_someone_elses_merchant_cant_be_confirmed(client, other_client, me, ai, mid_december):
    await _import(client, ai)
    [waiting] = (await client.get("/api/merchants")).json()["review"]
    await sign_in(other_client, "other@example.com")
    response = await other_client.post(
        f"/api/merchants/{waiting['id']}/confirm", json={"name": "Mine", "category": "dining"}
    )
    assert response.status_code == 404
    bad = await client.post(
        "/api/merchants/not-a-uuid/confirm", json={"name": "x", "category": "dining"}
    )
    assert bad.status_code == 404
