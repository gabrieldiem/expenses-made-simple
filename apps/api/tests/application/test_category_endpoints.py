"""Categories a person makes: usable everywhere a built-in one is, theirs alone, and removable."""

from tests.application.helpers import add_purchase, sign_in


async def _make(client, name: str, **extra) -> dict:
    response = await client.post("/api/categories", json={"name": name, **extra})
    assert response.status_code == 201, response.text
    return response.json()


async def test_an_own_category_files_purchases_and_shows_in_the_overview(client, me, mid_december):
    cloud = await _make(client, "Cloud")
    assert cloud["id"].startswith("c-") and cloud["own"] is True
    listed = (await client.get("/api/categories")).json()
    assert [c["id"] for c in listed][-1] == cloud["id"]
    assert listed[0] == {"id": "groceries", "name": None, "color": 1, "own": False}

    await add_purchase(client, category=cloud["id"], merchant_name="Hetzner")
    shares = (await client.get("/api/overview")).json()["categories"]
    assert [s["category"] for s in shares] == [cloud["id"]]


async def test_a_new_category_takes_the_least_used_color_unless_one_is_picked(client, me):
    first = await _make(client, "Cloud")
    second = await _make(client, "Kids")
    picked = await _make(client, "Pets", color=7)
    assert (first["color"], second["color"], picked["color"]) == (1, 2, 7)


async def test_names_are_unique_per_person_ignoring_case(client, me):
    await _make(client, "Cloud")
    response = await client.post("/api/categories", json={"name": "cloud"})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "category_name_taken"


async def test_deleting_one_moves_its_merchants_to_unsorted_and_its_purchases_follow(
    client, me, mid_december
):
    cloud = await _make(client, "Cloud")
    purchase = await add_purchase(client, category=cloud["id"], merchant_name="Hetzner")
    assert (await client.delete(f"/api/categories/{cloud['id']}")).status_code == 204

    listed = (await client.get("/api/transactions?month=2026-12")).json()
    mine = next(t for t in listed["items"] if t["id"] == purchase["id"])
    assert mine["category"] == "unsorted"
    assert cloud["id"] not in [c["id"] for c in (await client.get("/api/categories")).json()]


async def test_someone_elses_category_is_not_found_and_not_usable(
    client, other_client, me, mid_december
):
    cloud = await _make(client, "Cloud")
    await sign_in(other_client, "other@example.com")
    assert (
        await other_client.patch(f"/api/categories/{cloud['id']}", json={"name": "Mine"})
    ).status_code == 404
    assert (await other_client.delete(f"/api/categories/{cloud['id']}")).status_code == 404
    response = await other_client.post(
        "/api/transactions",
        json={
            "occurred_on": "2026-12-10",
            "amount_minor": 1000,
            "currency": "ARS",
            "category": cloud["id"],
            "merchant_name": "Hetzner",
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unknown_category"
