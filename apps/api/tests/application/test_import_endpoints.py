"""Statement imports: read by the AI, matched against memory, added or discarded."""

from tests.application.helpers import add_purchase
from services.errors import AiKeyRejected

PDF = b"%PDF-1.7 fake statement"

TABLE = """| Date | Description | Cur | Amount |
|---|---|---|---|
| 02/12 | COTO CICSA SUC 98 | ARS | 12.000,00 |
| 03/12 | COTO CICSA SUC 112 | ARS | 10.000,00 |
| 04/12 | MERPAGO*NOLAGASTROPUB | ARS | 68.400,00 |
| 05/12 | ZZZ*MISC 0041 | ARS | 1.200,00 |
| 06/12 | CURSOR, AI POWERED IDE | USD | 20.00 |
"""


async def _upload(client, data=PDF, media_type="application/pdf"):
    return await client.post(
        "/api/imports",
        content=data,
        headers={"Content-Type": media_type, "X-File-Name": "resumen.pdf"},
    )


async def test_a_statement_is_read_and_each_row_matched_by_memory_pattern_or_guess(
    client, me, ai, mid_december
):
    ai.markdown = TABLE.replace("| 02/12 | COTO CICSA SUC 98 | ARS | 12.000,00 |\n", "")
    ai.guesses = {
        "COTO CICSA SUC 112": ("Coto", "groceries", 97, "A supermarket chain."),
        "MERPAGO*NOLAGASTROPUB": ("Nola", "dining", 81, "A gastropub."),
        "ZZZ*MISC 0041": ("Unknown", "shopping", 15, "Nothing identifies it."),
        "CURSOR, AI POWERED IDE": ("Cursor", "subscriptions", 93, "A code editor."),
    }
    first = await _upload(client)
    assert first.status_code == 202
    item = (await client.get(f"/api/imports/{first.json()['id']}")).json()
    assert item["status"] == "ready" and item["reading_model"] == "claude-haiku-5-5"
    assert [(r["descriptor"], r["match"], r["category"]) for r in item["rows"]] == [
        ("COTO CICSA SUC 112", "ai", "groceries"),
        ("MERPAGO*NOLAGASTROPUB", "ai", "dining"),
        ("ZZZ*MISC 0041", "unknown", "unsorted"),
        ("CURSOR, AI POWERED IDE", "ai", "subscriptions"),
    ]
    added = await client.post(f"/api/imports/{item['id']}/add", json={})
    assert added.json() == {"added": 4}

    # The second statement: memory knows Coto (and its other branches), and the same purchase
    # read twice is a duplicate.
    ai.markdown = TABLE
    ai.calls.clear()
    second = (await _upload(client)).json()
    rows = (await client.get(f"/api/imports/{second['id']}")).json()["rows"]
    assert [r["match"] for r in rows] == [
        "pattern",
        "duplicate",
        "duplicate",
        "duplicate",
        "duplicate",
    ]
    assert [kind for kind, _, _ in ai.calls] == ["read"]
    assert (await client.post(f"/api/imports/{second['id']}/add", json={})).json() == {"added": 1}


async def test_guesses_below_the_threshold_wait_in_the_review_queue(client, me, ai, mid_december):
    ai.markdown = TABLE
    ai.guesses = {"MERPAGO*NOLAGASTROPUB": ("Nola", "dining", 81, "A gastropub.")}
    item = (await _upload(client)).json()
    await client.post(f"/api/imports/{item['id']}/add", json={"skip": [0]})
    memory = (await client.get("/api/merchants")).json()
    review = {m["descriptor"]: m["status"] for m in memory["review"]}
    assert review["MERPAGO*NOLAGASTROPUB"] == "guessed"
    assert review["ZZZ*MISC 0041"] == "unknown"
    assert "COTO CICSA SUC 98" not in review  # skipped


async def test_the_merchant_prompt_sends_rules_and_confirmed_merchants(
    client, me, ai, mid_december
):
    await client.post("/api/ai/rules", json={"text": "MERPAGO* is Mercado Pago"})
    ai.markdown = TABLE
    await _upload(client)
    guess_prompt = next(system for kind, _, system in ai.calls if kind == "guess")
    assert "MERPAGO* is Mercado Pago" in guess_prompt
    read_prompt = next(system for kind, _, system in ai.calls if kind == "read")
    assert "| Date | Description | Cur | Amount |" in read_prompt


async def test_without_a_key_the_import_fails_with_a_code_and_the_file_is_dropped(
    client, ai, mid_december
):
    await client.post("/api/auth/dev-login", json={"email": "nokey@example.com"})
    item = (await _upload(client)).json()
    failed = (await client.get(f"/api/imports/{item['id']}")).json()
    assert (failed["status"], failed["error_code"]) == ("failed", "ai_not_configured")
    assert ai.calls == []


async def test_a_provider_error_and_an_unreadable_answer_fail_with_their_codes(
    client, me, ai, mid_december
):
    ai.error = AiKeyRejected("401")
    item = (await _upload(client)).json()
    assert (await client.get(f"/api/imports/{item['id']}")).json()[
        "error_code"
    ] == "ai_key_rejected"
    ai.error, ai.markdown = None, "Sorry, the image is too blurry."
    item = (await _upload(client)).json()
    assert (await client.get(f"/api/imports/{item['id']}")).json()[
        "error_code"
    ] == "statement_unreadable"


async def test_only_pdfs_and_pictures_within_the_size_limit_are_taken(client, me, ai, monkeypatch):
    refused = await _upload(client, b"hello", "text/plain")
    assert refused.status_code == 415
    assert refused.json()["detail"]["code"] == "file_not_supported"
    monkeypatch.setattr("dependencies.settings.ai_max_file_mb", 1)
    too_big = await _upload(client, b"x" * (1024 * 1024 + 1), "image/png")
    assert too_big.status_code == 413


async def test_an_import_is_added_once_and_can_be_discarded(client, me, ai, mid_december):
    ai.markdown = TABLE
    item = (await _upload(client)).json()
    assert (await client.post(f"/api/imports/{item['id']}/add", json={})).status_code == 200
    again = await client.post(f"/api/imports/{item['id']}/add", json={})
    assert again.status_code == 409 and again.json()["detail"]["code"] == "import_not_ready"
    assert (await client.delete(f"/api/imports/{item['id']}")).status_code == 204
    # The purchases stay.
    listed = (await client.get("/api/transactions?month=2026-12")).json()
    assert len(listed["items"]) == 5
    assert await add_purchase(client)
