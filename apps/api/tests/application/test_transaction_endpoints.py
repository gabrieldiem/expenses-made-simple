"""Purchases added by hand, listed by month in any currency, changed and deleted."""

from tests.application.helpers import add_purchase, sign_in


async def _rate(client, month: str, per_usd: str) -> None:
    response = await client.put(f"/api/rates/{month}/ARS", json={"per_usd": per_usd})
    assert response.status_code == 204, response.text


async def test_a_purchase_typed_by_hand_is_yours_and_remembers_its_merchant(
    client, me, mid_december
):
    first = await add_purchase(client, merchant_name="Feria del barrio", note="  tomatoes ")
    assert first["trust"] == "you" and first["note"] == "tomatoes"
    assert first["merchant"]["status"] == "confirmed" and first["descriptor"] is None
    second = await add_purchase(client, merchant_name="feria DEL barrio", amount_minor=500_000)
    assert second["merchant"]["id"] == first["merchant"]["id"]


async def test_a_month_lists_newest_first_with_each_value_at_its_own_months_rate(
    client, me, mid_december
):
    await _rate(client, "2026-11", "1400")
    await _rate(client, "2026-12", "1450")
    await add_purchase(client, occurred_on="2026-12-02", amount_minor=145_000)
    await add_purchase(
        client,
        occurred_on="2026-12-09",
        amount_minor=2_000,
        currency="USD",
        merchant_name="Steam",
        category="shopping",
    )
    await add_purchase(client, occurred_on="2026-11-30", amount_minor=140_000)
    listed = (await client.get("/api/transactions?month=2026-12&currency=USD")).json()
    assert [(i["occurred_on"], i["value"]) for i in listed["items"]] == [
        ("2026-12-09", 2_000),
        ("2026-12-02", 100),
    ]
    assert listed["total"] == 2_100
    november = (await client.get("/api/transactions?month=2026-11&currency=USD")).json()
    assert november["items"][0]["value"] == 100


async def test_filters_by_category_and_text(client, me, mid_december):
    await add_purchase(client, merchant_name="Coto", category="groceries")
    await add_purchase(client, merchant_name="Uber", category="transport", note="airport")
    by_category = (await client.get("/api/transactions?month=2026-12&category=transport")).json()
    assert [i["merchant"]["name"] for i in by_category["items"]] == ["Uber"]
    by_text = (await client.get("/api/transactions?month=2026-12&q=AIRPORT")).json()
    assert [i["merchant"]["name"] for i in by_text["items"]] == ["Uber"]


async def test_a_category_change_applies_to_that_purchase_only(client, me, mid_december):
    one = await add_purchase(client, merchant_name="Mercado Libre", category="shopping")
    two = await add_purchase(client, merchant_name="Mercado Libre", category="shopping")
    changed = await client.patch(f"/api/transactions/{one['id']}", json={"category": "home"})
    assert changed.json()["category"] == "home"
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    assert {i["id"]: i["category"] for i in listed} == {one["id"]: "home", two["id"]: "shopping"}


async def test_payment_method_can_be_set_and_cleared(client, me, mid_december):
    card = (await client.post("/api/payment-methods", json={"name": "Visa Galicia"})).json()
    bought = await add_purchase(client, payment_method_id=card["id"])
    assert bought["payment_method_id"] == card["id"]
    cleared = await client.patch(
        f"/api/transactions/{bought['id']}", json={"payment_method_id": None}
    )
    assert cleared.json()["payment_method_id"] is None
    kept = await client.patch(f"/api/transactions/{bought['id']}", json={"note": "x"})
    assert kept.json()["payment_method_id"] is None


async def test_bad_input_is_refused_with_a_code(client, me, mid_december):
    base = {
        "occurred_on": "2026-12-10",
        "amount_minor": 100,
        "currency": "ARS",
        "category": "groceries",
        "merchant_name": "X",
    }
    cases = [
        ({"currency": "JPY"}, "unknown_currency"),
        ({"category": "pets"}, "unknown_category"),
        ({"occurred_on": "2026-12-20"}, "date_out_of_range"),
    ]
    for change, code in cases:
        response = await client.post("/api/transactions", json={**base, **change})
        assert response.status_code == 422 and response.json()["detail"]["code"] == code


async def test_someone_elses_purchase_is_not_found(client, other_client, me, mid_december):
    mine = await add_purchase(client)
    await sign_in(other_client, "other@example.com")
    for method, body in (("patch", {"note": "x"}), ("delete", None)):
        kwargs = {"json": body} if body else {}
        response = await getattr(other_client, method)(f"/api/transactions/{mine['id']}", **kwargs)
        assert response.status_code == 404
    assert (await other_client.get("/api/transactions?month=2026-12")).json()["items"] == []
    assert (await client.delete(f"/api/transactions/{mine['id']}")).status_code == 204


async def test_many_purchases_across_months_get_a_card_at_once(client, me, mid_december):
    card = (await client.post("/api/payment-methods", json={"name": "Visa Galicia"})).json()
    ids = [
        (await add_purchase(client, occurred_on=day))["id"]
        for day in ("2026-10-03", "2026-11-20", "2026-12-10")
    ]
    every = (await client.get("/api/transactions?month=all")).json()
    assert every["month"] is None and {i["id"] for i in every["items"]} == set(ids)
    changed = await client.patch(
        "/api/transactions", json={"ids": ids, "payment_method_id": card["id"]}
    )
    assert changed.json() == {"count": 3}
    every = (await client.get("/api/transactions?month=all")).json()["items"]
    assert {i["payment_method_id"] for i in every} == {card["id"]}
    await client.patch(
        "/api/transactions", json={"ids": ids[:1], "category": "dining", "payment_method_id": None}
    )
    october = (await client.get("/api/transactions?month=2026-10")).json()["items"][0]
    assert (october["category"], october["payment_method_id"]) == ("dining", None)


async def test_many_purchases_go_at_once_but_only_all_of_them_and_only_yours(
    client, other_client, me, mid_december
):
    mine = [(await add_purchase(client))["id"] for _ in range(2)]
    await sign_in(other_client, "other@example.com")
    theirs = (await add_purchase(other_client))["id"]
    refused = await client.post("/api/transactions/delete", json={"ids": [*mine, theirs]})
    assert (refused.status_code, refused.json()["detail"]["code"]) == (404, "transaction_not_found")
    blocked = await client.patch("/api/transactions", json={"ids": [theirs], "category": "dining"})
    assert blocked.status_code == 404
    assert len((await client.get("/api/transactions")).json()["items"]) == 2
    gone = await client.post("/api/transactions/delete", json={"ids": mine})
    assert gone.json() == {"count": 2}
    assert (await client.get("/api/transactions")).json()["items"] == []
    nothing = await client.patch("/api/transactions", json={"ids": mine})
    assert nothing.status_code == 422
