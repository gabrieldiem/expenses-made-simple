"""Payment methods changed after the fact: their purchases follow, and they stay theirs alone."""

from tests.application.helpers import add_purchase, sign_in


async def _make(client, name: str, kind: str = "card") -> dict:
    response = await client.post("/api/payment-methods", json={"name": name, "kind": kind})
    assert response.status_code == 201, response.text
    return response.json()


async def test_renaming_and_changing_the_kind_carries_its_purchases_along(client, me, mid_december):
    card = await _make(client, "Visa")
    await add_purchase(client, payment_method_id=card["id"])

    renamed = await client.patch(f"/api/payment-methods/{card['id']}", json={"name": "Visa 4821"})
    assert renamed.json() == {"id": card["id"], "name": "Visa 4821", "kind": "card"}
    debit = await client.patch(f"/api/payment-methods/{card['id']}", json={"kind": "account"})
    assert debit.json() == {"id": card["id"], "name": "Visa 4821", "kind": "account"}

    slices = (await client.get("/api/overview")).json()["payment_methods"]
    assert [(s["key"], s["label"]) for s in slices] == [(card["id"], "Visa 4821")]


async def test_a_new_name_is_unique_ignoring_case_but_its_own_case_can_change(client, me):
    visa = await _make(client, "Visa")
    await _make(client, "Amex")
    taken = await client.patch(f"/api/payment-methods/{visa['id']}", json={"name": "amex"})
    assert taken.status_code == 409
    assert taken.json()["detail"]["code"] == "payment_method_name_taken"
    recased = await client.patch(f"/api/payment-methods/{visa['id']}", json={"name": "VISA"})
    assert recased.status_code == 200 and recased.json()["name"] == "VISA"


async def test_someone_elses_payment_method_is_not_found(client, other_client, me):
    visa = await _make(client, "Visa")
    await sign_in(other_client, "other@example.com")
    response = await other_client.patch(f"/api/payment-methods/{visa['id']}", json={"kind": "cash"})
    assert response.status_code == 404
    assert (await client.get("/api/payment-methods")).json()[0]["kind"] == "card"
