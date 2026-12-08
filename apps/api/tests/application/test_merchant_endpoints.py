"""Merchant memory: confirming, dressing up and merging merchants moves every purchase."""

from urllib.parse import quote

from tests.application.helpers import add_purchase, sign_in
from tests.files import png

TABLE = """| Date | Description | Cur | Amount | Kind |
|---|---|---|---|---|
| 04/12/2026 | MERPAGO*4417QR | ARS | 3.000,00 | purchase |
| 09/12/2026 | MERPAGO*4417QR | ARS | 5.000,00 | purchase |
"""


async def _import(client, ai):
    ai.markdown = TABLE
    ai.guesses = {"MERPAGO*4417QR": ("Corner kiosk", "groceries", 30, "Small QR payments.")}
    headers = {"Content-Type": "image/jpeg", "X-File-Name": quote("ticket.jpg")}
    item = (await client.post("/api/imports", content=b"img", headers=headers)).json()
    await client.post(f"/api/imports/{item['id']}/add", json={})


async def test_confirming_files_every_purchase_and_leaves_the_queue(client, me, ai, mid_december):
    await _import(client, ai)
    [waiting] = (await client.get("/api/merchants")).json()["review"]
    assert (waiting["status"], waiting["category"], waiting["purchases"], waiting["total"]) == (
        "unknown",
        "unsorted",
        2,
        800_000,
    )
    assert [d["descriptor"] for d in waiting["descriptors"]] == ["MERPAGO*4417QR"]
    confirmed = await client.post(
        f"/api/merchants/{waiting['id']}/confirm",
        json={"name": "Kiosco Pepe", "category": "groceries"},
    )
    assert confirmed.json()["merchant"]["trust"] == "you"
    assert (await client.get("/api/merchants")).json()["review"] == []
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    assert {
        (i["merchant"]["name"], i["category"], i["trust"], i["descriptor"]) for i in listed
    } == {("Kiosco Pepe", "groceries", "you", "MERPAGO*4417QR")}


async def test_an_emoji_and_a_logo_dress_a_merchant_up_and_go_away_again(
    client, me, ai, mid_december
):
    bought = await add_purchase(client, merchant_name="Farmacity", category="health")
    merchant_id = bought["merchant"]["id"]
    styled = await client.patch(f"/api/merchants/{merchant_id}", json={"emoji": "💊"})
    assert styled.json()["merchant"]["emoji"] == "💊"
    assert (
        await client.patch(f"/api/merchants/{merchant_id}", json={"emoji": "abc"})
    ).status_code == 422
    with_logo = await client.put(
        f"/api/merchants/{merchant_id}/logo",
        content=png((400, 200)),
        headers={"Content-Type": "image/png"},
    )
    version = with_logo.json()["merchant"]["logo_version"]
    assert version == 1
    image = await client.get(f"/api/merchants/{merchant_id}/logo?v={version}")
    assert image.headers["content-type"] == "image/png" and image.content.startswith(b"\x89PNG")
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    assert listed[0]["merchant"]["logo_version"] == 1 and listed[0]["merchant"]["emoji"] == "💊"
    assert (
        await client.put(f"/api/merchants/{merchant_id}/logo", content=b"not an image")
    ).status_code == 415
    removed = await client.delete(f"/api/merchants/{merchant_id}/logo")
    assert removed.json()["merchant"]["logo_version"] is None
    assert (await client.get(f"/api/merchants/{merchant_id}/logo")).status_code == 404
    cleared = await client.patch(f"/api/merchants/{merchant_id}", json={"emoji": None})
    assert cleared.json()["merchant"]["emoji"] is None


async def test_merging_moves_descriptors_and_purchases_into_one_merchant(
    client, me, ai, mid_december
):
    await _import(client, ai)
    [kiosk] = (await client.get("/api/merchants")).json()["review"]
    bought = await add_purchase(
        client, merchant_name="Kiosco Pepe", category="groceries", amount_minor=100_000
    )
    target = bought["merchant"]["id"]
    merged = await client.post(f"/api/merchants/{kiosk['id']}/merge", json={"into": target})
    after = merged.json()["merchant"]
    assert (after["name"], after["purchases"], [d["descriptor"] for d in after["descriptors"]]) == (
        "Kiosco Pepe",
        3,
        ["MERPAGO*4417QR"],
    )
    assert (
        await client.post(f"/api/merchants/{target}/merge", json={"into": target})
    ).status_code == 422
    names = {m["name"] for m in (await client.get("/api/merchants")).json()["known"]}
    assert "Corner kiosk" not in names


async def test_someone_elses_merchant_cant_be_touched(client, other_client, me, ai, mid_december):
    await _import(client, ai)
    [waiting] = (await client.get("/api/merchants")).json()["review"]
    await sign_in(other_client, "other@example.com")
    for method, path, body in (
        ("post", "confirm", {"name": "Mine", "category": "dining"}),
        ("patch", "", {"emoji": "🙂"}),
        ("post", "merge", {"into": waiting["id"]}),
    ):
        url = f"/api/merchants/{waiting['id']}" + (f"/{path}" if path else "")
        assert (await getattr(other_client, method)(url, json=body)).status_code == 404
    assert (await other_client.get(f"/api/merchants/{waiting['id']}/logo")).status_code == 404
