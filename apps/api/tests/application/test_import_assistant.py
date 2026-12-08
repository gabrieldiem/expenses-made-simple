"""The import assistant: it sees the import and what the app knows, proposes, and changes
nothing until the person approves; what they approve is stored at once."""

from urllib.parse import quote

from services.errors import AiKeyRejected
from tests.application.helpers import sign_in
from tests.files import text_pdf

PDF = text_pdf(["VISA GALICIA - RESUMEN", "02-Dic-26 COTO CICSA SUC 98 12.000,00"])
TABLE = """Card: Visa Banco Galicia ending 4821

| Date | Description | Cur | Amount | Kind |
|---|---|---|---|---|
| 02/12/2026 | FARMACITY 215 | ARS | 12.000,00 | purchase |
| 05/12/2026 | EXPRESS 0041 | ARS | 1.200,00 | purchase |
| 06/12/2026 | HETZNER ONLINE GMBH | USD | 53,82 | purchase |
"""
GUESSES = {
    "FARMACITY 215": ("Farmacity", "health", 97, "A pharmacy chain."),
    "EXPRESS 0041": ("Express", "shopping", 20, "Too generic to tell."),
    "HETZNER ONLINE GMBH": ("Hetzner", "subscriptions", 90, "A hosting company."),
}


def _action(kind: str, rows=(), value="", detail="") -> dict:
    return {"type": kind, "rows": list(rows), "value": value, "detail": detail, "why": "because"}


async def _read(client, ai, answers=None) -> dict:
    ai.markdown, ai.guesses, ai.answers = TABLE, GUESSES, list(answers or [])
    headers = {"Content-Type": "application/pdf", "X-File-Name": quote("resumen.pdf")}
    started = await client.post("/api/imports", content=PDF, headers=headers)
    assert started.status_code == 202, started.text
    return (await client.get(f"/api/imports/{started.json()['id']}")).json()


async def test_the_first_look_proposes_only_what_the_app_can_carry_out(
    client, me, ai, mid_december
):
    answer = {
        "message": "EXPRESS is probably Carrefour Express. Which card is this?",
        "actions": [
            _action("set_merchant", [1], "Carrefour Express"),
            _action("set_category", [99], "groceries"),  # no such line
            _action("set_category", [1], "nope"),  # no such category
            _action("use_payment_method", value="new:Visa Galicia 4821"),
            _action("new_payment_method", value="Visa Galicia 4821", detail="plastic"),
            _action("use_payment_method", value="not-an-id"),
        ],
        "questions": [{"text": "Is EXPRESS 0041 a supermarket?", "options": ["Yes", "No", ""]}],
    }
    item = await _read(client, ai, [answer])
    assistant = item["assistant"]
    assert (assistant["busy"], assistant["notice"]) == (False, None)
    [turn] = assistant["turns"]
    assert (turn["role"], turn["text"]) == ("assistant", answer["message"])
    actions = turn["proposal"]["actions"]
    assert [(a["type"], a["value"], a["detail"]) for a in actions] == [
        ("set_merchant", "Carrefour Express", ""),
        ("use_payment_method", "new:Visa Galicia 4821", ""),
        ("new_payment_method", "Visa Galicia 4821", "card"),
    ]
    assert turn["proposal"]["questions"][0]["options"] == ["Yes", "No"]
    # It saw the import as it is: every line, how each was found, and the card line.
    [first] = ai.turns
    assert [t.role for t in first] == ["person"]
    assert "EXPRESS 0041" in first[0].text and "Visa Banco Galicia ending 4821" in first[0].text
    # Nothing changed yet.
    assert item["rows"][1]["name"] == "Express" and item["payment_method_id"] is None


async def test_approving_carries_out_only_the_kept_actions_and_stores_what_they_teach(
    client, me, ai, mid_december
):
    answer = {
        "message": "Here you go.",
        "actions": [
            _action("new_category", value="Cloud"),
            _action("set_category", [2], "new:Cloud"),
            _action("add_rule", value="Anything from Hetzner is Cloud."),
            _action("set_merchant", [1], "Carrefour Express"),
            _action("leave_out", [0]),
        ],
        "questions": [],
    }
    item = await _read(client, ai, [answer])
    proposal = item["assistant"]["turns"][0]["proposal"]
    keep = [a["id"] for a in proposal["actions"] if a["type"] != "leave_out"]
    path = f"/api/imports/{item['id']}/assistant/proposals/{proposal['id']}"
    applied = (await client.post(path, json={"actions": keep})).json()

    cloud = [c for c in (await client.get("/api/categories")).json() if c["own"]]
    assert [c["name"] for c in cloud] == ["Cloud"]
    rows = applied["rows"]
    assert rows[2]["category"] == cloud[0]["id"]
    assert (rows[1]["name"], rows[1]["match"]) == ("Carrefour Express", "edited")
    assert rows[0]["included"] is True
    rules = [r["text"] for r in (await client.get("/api/ai/rules")).json()]
    assert rules == ["Anything from Hetzner is Cloud."]
    after = applied["assistant"]["turns"][0]["proposal"]
    assert after["state"] == "answered"
    assert [a["state"] for a in after["actions"]] == [
        "applied",
        "applied",
        "applied",
        "applied",
        "skipped",
    ]
    assert (await client.post(path, json={"actions": keep})).status_code == 404


async def test_talking_to_it_sends_the_whole_conversation_and_what_it_knows(
    client, me, ai, mid_december
):
    await client.post("/api/payment-methods", json={"name": "Amex 1004"})
    await client.post("/api/ai/rules", json={"text": "PedidosYa MARKET is groceries."})
    item = await _read(client, ai)
    sent = await client.post(
        f"/api/imports/{item['id']}/assistant", json={"message": "Hetzner is Cloud"}
    )
    assert sent.status_code == 202
    after = (await client.get(f"/api/imports/{item['id']}")).json()["assistant"]
    assert [t["role"] for t in after["turns"]] == ["assistant", "person", "assistant"]
    assert after["busy"] is False

    last = ai.turns[-1]
    assert [t.role for t in last] == ["person", "assistant", "person"]
    assert "Hetzner is Cloud" in last[-1].text and "HETZNER ONLINE GMBH" in last[-1].text
    [(_, _, system)] = [c for c in ai.calls if c[0] == "assist"][-1:]
    assert "Amex 1004" in system and "PedidosYa MARKET is groceries." in system

    preview = (await client.get("/api/ai/prompts/assistant")).json()
    personal = "".join(s["text"] for s in preview["segments"] if s["personal"])
    assert "Amex 1004" in personal and "PedidosYa MARKET is groceries." in personal


async def test_when_it_cant_answer_the_lines_stay_and_it_says_why(client, me, ai, mid_december):
    item = await _read(client, ai)
    ai.error = AiKeyRejected("401")
    await client.post(f"/api/imports/{item['id']}/assistant", json={"message": "try"})
    after = (await client.get(f"/api/imports/{item['id']}")).json()
    assert (after["assistant"]["busy"], after["assistant"]["notice"]) == (False, "ai_key_rejected")
    assert after["rows"] == item["rows"]


async def test_someone_elses_import_has_no_assistant_for_them(
    client, other_client, me, ai, mid_december
):
    item = await _read(client, ai)
    proposal = item["assistant"]["turns"][0]["proposal"]["id"]
    await sign_in(other_client, "other@example.com")
    base = f"/api/imports/{item['id']}/assistant"
    assert (await other_client.post(base, json={"message": "hi"})).status_code == 404
    applied = await other_client.post(f"{base}/proposals/{proposal}", json={"actions": []})
    assert applied.status_code == 404


async def test_a_new_answer_never_repeats_a_change_already_proposed(client, me, ai, mid_december):
    rule = _action("add_rule", value="Anything from Hetzner is Cloud.")
    first = {"message": "One.", "actions": [rule], "questions": []}
    again = {
        "message": "Two.",
        "actions": [rule, _action("set_merchant", [1], "Carrefour Express")],
        "questions": [],
    }
    item = await _read(client, ai, [first, again])
    await client.post(f"/api/imports/{item['id']}/assistant", json={"message": "and EXPRESS?"})
    turns = (await client.get(f"/api/imports/{item['id']}")).json()["assistant"]["turns"]
    assert [a["type"] for a in turns[2]["proposal"]["actions"]] == ["set_merchant"]


async def test_a_rule_they_already_have_isnt_added_twice(client, me, ai, mid_december):
    await client.post("/api/ai/rules", json={"text": "Anything from Hetzner is Cloud."})
    answer = {
        "message": "Saved.",
        "actions": [_action("add_rule", value="anything from Hetzner is cloud.")],
        "questions": [],
    }
    item = await _read(client, ai, [answer])
    proposal = item["assistant"]["turns"][0]["proposal"]
    path = f"/api/imports/{item['id']}/assistant/proposals/{proposal['id']}"
    await client.post(path, json={"actions": [proposal["actions"][0]["id"]]})
    rules = [r["text"] for r in (await client.get("/api/ai/rules")).json()]
    assert rules == ["Anything from Hetzner is Cloud."]


async def test_categories_and_cards_named_plainly_are_understood(client, me, ai, mid_december):
    amex = (await client.post("/api/payment-methods", json={"name": "Amex 1004"})).json()
    answer = {
        "message": "Done.",
        "actions": [
            _action("new_category", value="Cloud & AI"),
            _action("set_category", [2], "Cloud & AI"),
            _action("set_category", [0], "Groceries"),
            _action("use_payment_method", value="amex 1004"),
        ],
        "questions": [],
    }
    item = await _read(client, ai, [answer])
    actions = item["assistant"]["turns"][0]["proposal"]["actions"]
    assert [(a["type"], a["value"]) for a in actions] == [
        ("new_category", "Cloud & AI"),
        ("set_category", "new:Cloud & AI"),
        ("set_category", "groceries"),
        ("use_payment_method", amex["id"]),
    ]
