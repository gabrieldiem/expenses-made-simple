"""The overview: totals in either currency, compared at the same point of last month."""

from tests.application.helpers import add_purchase


async def _setup(client):
    for month, rate in (("2026-11", "1400"), ("2026-12", "1500")):
        await client.put(f"/api/rates/{month}/ARS", json={"per_usd": rate})
    await add_purchase(
        client,
        occurred_on="2026-11-04",
        amount_minor=1_400_000,
        merchant_name="Netflix",
        category="subscriptions",
    )
    await add_purchase(
        client, occurred_on="2026-11-10", amount_minor=2_800_000, merchant_name="Coto"
    )
    await add_purchase(
        client, occurred_on="2026-11-28", amount_minor=9_000_000, merchant_name="Coto"
    )
    await add_purchase(
        client,
        occurred_on="2026-12-04",
        amount_minor=1_500_000,
        merchant_name="Netflix",
        category="subscriptions",
    )
    await add_purchase(
        client,
        occurred_on="2026-12-09",
        amount_minor=2_000,
        currency="USD",
        merchant_name="Steam",
        category="shopping",
    )


async def test_this_month_so_far_against_the_same_days_of_last_month(client, me, mid_december):
    await _setup(client)
    data = (await client.get("/api/overview")).json()
    assert (data["month"], data["in_progress"], data["days_counted"]) == ("2026-12", True, 16)
    # 15.000 ARS + US$ 20 at 1.500 = 45.000 ARS; November up to the 16th: 14.000 + 28.000.
    assert data["total"] == 4_500_000
    assert data["previous_total"] == 4_200_000
    assert data["rates"] == {"ARS": "1500", "USD": "1"}
    assert {s["key"]: (s["value"], s["original"]) for s in data["charged_in"]} == {
        "ARS": (1_500_000, 1_500_000),
        "USD": (3_000_000, 2_000),
    }
    assert data["cumulative"][3] == 1_500_000 and data["cumulative"][-1] == 4_500_000
    assert len(data["previous_cumulative"]) == 30


async def test_the_same_month_in_dollars_converts_each_purchase_at_its_months_rate(
    client, me, mid_december
):
    await _setup(client)
    data = (await client.get("/api/overview?month=2026-11&currency=USD")).json()
    assert data["in_progress"] is False
    assert data["total"] == 9_429  # 132.000 ARS at 1.400
    assert [c["category"] for c in data["categories"]] == ["groceries", "subscriptions"]


async def test_a_monthly_charge_is_recurring_and_counts_as_fixed(client, me, mid_december):
    await _setup(client)
    data = (await client.get("/api/overview")).json()
    [netflix] = data["recurring"]
    assert (netflix["name"], netflix["day_of_month"], netflix["next_on"]) == (
        "Netflix",
        4,
        "2027-01-04",
    )
    assert {s["key"]: s["value"] for s in data["fixed"]} == {
        "recurring": 1_500_000,
        "everyday": 3_000_000,
    }
    assert [i["key"] for i in data["insights"]] == [
        "insight_moved",
        "insight_all_sorted",
        "insight_pace",
    ]


async def test_future_months_and_unknown_currencies_are_refused(client, me, mid_december):
    assert (await client.get("/api/overview?month=2027-01")).json()["detail"][
        "code"
    ] == "invalid_month"
    assert (await client.get("/api/overview?month=december")).status_code == 422
    assert (await client.get("/api/overview?currency=JPY")).json()["detail"][
        "code"
    ] == "unknown_currency"


async def test_an_empty_account_still_has_an_overview(client, me, mid_december):
    data = (await client.get("/api/overview")).json()
    assert data["total"] == 0 and data["months"][-1] == "2026-12" and len(data["months"]) == 6
    assert (
        data["insights"][0]["key"] == "insight_moved"
        or data["insights"][0]["key"] == "insight_first_month"
    )
