"""Statement imports: read in memory, matched against memory, added or discarded, and never
stored or logged beyond the purchases that are added."""

import logging
from urllib.parse import quote

from sqlalchemy import inspect, select, text

from db.tables.merchant import Merchant
from db.tables.merchant_descriptor import MerchantDescriptor
from services.ai_types import Document
from services.errors import AiKeyRejected
from tests.files import encrypted, text_pdf

PDF = text_pdf(["VISA GALICIA - RESUMEN", "02-Dic-26 COTO CICSA SUC 98 12.000,00"])

TABLE = """| Date | Description | Cur | Amount | Kind |
|---|---|---|---|---|
| 02/12/2026 | FARMACITY 215 | ARS | 12.000,00 | purchase |
| 03/12/2026 | FARMACITY SUC CABILDO | ARS | 10.000,00 | purchase |
| 04/12/2026 | MERPAGO*NOLAGASTROPUB | ARS | 68.400,00 | purchase |
| 05/12/2026 | ZZZ*MISC 0041 | ARS | 1.200,00 | purchase |
| 06/12/2026 | CURSOR, AI POWERED IDE | USD | 20.00 | purchase |
| 07/12/2026 | SU PAGO EN PESOS | ARS | -100.000,00 | payment |
"""

GUESSES = {
    "FARMACITY 215": ("Farmacity", "health", 97, "A pharmacy chain."),
    "FARMACITY SUC CABILDO": ("Farmacity", "health", 96, "The same pharmacy chain."),
    "MERPAGO*NOLAGASTROPUB": ("Nola", "dining", 81, "A gastropub."),
    "ZZZ*MISC 0041": ("Unknown", "shopping", 15, "Nothing identifies it."),
    "CURSOR, AI POWERED IDE": ("Cursor", "subscriptions", 93, "A code editor."),
}


async def _upload(
    client, data=PDF, media_type="application/pdf", name="resumen dic.pdf", password=""
):
    headers = {"Content-Type": media_type, "X-File-Name": quote(name)}
    if password:
        headers["X-File-Password"] = quote(password)
    return await client.post("/api/imports", content=data, headers=headers)


async def _read(client, ai, markdown=TABLE, guesses=None, **upload):
    ai.markdown, ai.guesses = markdown, GUESSES if guesses is None else guesses
    started = await _upload(client, **upload)
    assert started.status_code == 202, started.text
    return (await client.get(f"/api/imports/{started.json()['id']}")).json()


async def test_a_pdf_with_text_sends_only_its_text_and_each_row_is_matched(
    client, me, ai, mid_december
):
    item = await _read(client, ai)
    assert (item["status"], item["how"], item["model"]) == ("ready", "text", "Claude Haiku 5.5")
    assert isinstance(ai.sources[0], str) and "COTO CICSA SUC 98" in ai.sources[0]
    assert item["file_name"] == "resumen dic.pdf"
    assert [(r["descriptor"], r["match"], r["category"]) for r in item["rows"]] == [
        ("FARMACITY 215", "ai", "health"),
        ("FARMACITY SUC CABILDO", "ai", "health"),
        ("MERPAGO*NOLAGASTROPUB", "ai", "dining"),
        ("ZZZ*MISC 0041", "unknown", "unsorted"),
        ("CURSOR, AI POWERED IDE", "ai", "subscriptions"),
    ]
    assert item["skipped"] == {"payment": 1}
    # Reading, guessing, and the assistant's first look.
    assert item["usage"] == {
        "input_tokens": 20_000,
        "output_tokens": 1_500,
        "cost_usd": "0.00275000",
    }


async def test_two_store_ids_guessed_as_one_merchant_become_one_merchant_with_two_descriptors(
    client, me, ai, db_session, mid_december
):
    item = await _read(client, ai)
    assert (await client.post(f"/api/imports/{item['id']}/add", json={})).json() == {
        "added": 5,
        "already": 0,
    }
    farmacity = (
        (await db_session.execute(select(Merchant).where(Merchant.name == "Farmacity")))
        .scalars()
        .all()
    )
    assert len(farmacity) == 1
    descriptors = (
        (
            await db_session.execute(
                select(MerchantDescriptor.descriptor).where(
                    MerchantDescriptor.merchant_id == farmacity[0].id
                )
            )
        )
        .scalars()
        .all()
    )
    assert sorted(descriptors) == ["FARMACITY 215", "FARMACITY SUC CABILDO"]


async def test_a_new_store_of_a_known_merchant_joins_it_by_stem_or_by_name(
    client, me, ai, mid_december
):
    first = await _read(client, ai)
    await client.post(f"/api/imports/{first['id']}/add", json={})
    second_table = TABLE.replace(
        "FARMACITY 215 | ARS | 12.000,00", "FARMACITY 98 | ARS | 7.000,00"
    ).replace("FARMACITY SUC CABILDO | ARS | 10.000,00", "FARMACITY ALTO PALERMO | ARS | 5.000,00")
    guesses = {"FARMACITY ALTO PALERMO": ("Farmacity", "health", 95, "The pharmacy chain.")}
    second = await _read(client, ai, markdown=second_table, guesses=guesses)
    matches = {r["descriptor"]: (r["match"], r["name"]) for r in second["rows"]}
    assert matches["FARMACITY 98"] == ("pattern", "Farmacity")
    assert matches["FARMACITY ALTO PALERMO"] == ("name", "Farmacity")
    assert matches["MERPAGO*NOLAGASTROPUB"][0] == "duplicate"
    await client.post(f"/api/imports/{second['id']}/add", json={})
    [farmacity] = [
        m for m in (await client.get("/api/merchants")).json()["known"] if m["name"] == "Farmacity"
    ]
    assert len(farmacity["descriptors"]) == 4 and farmacity["purchases"] == 4


# The same statement as a screenshot: the reading model gets a few characters wrong, and memory
# doesn't know the misread descriptors.
SCREENSHOT_TABLE = (
    TABLE.replace("FARMACITY 215", "FARMACITY 2l5")
    .replace("MERPAGO*NOLAGASTROPUB", "MERPAGO*NOLAGASTR0PUB")
    .replace("ZZZ*MISC 0041", "ZZZ*MISC 004I")
)
PNG = {"data": b"\x89PNG screenshot", "media_type": "image/png", "name": "captura.png"}


async def test_the_same_statement_from_a_screenshot_is_recognized_and_not_added_twice(
    client, me, ai, mid_december
):
    first = await _read(client, ai)
    await client.post(f"/api/imports/{first['id']}/add", json={})
    again = await _read(client, ai, markdown=SCREENSHOT_TABLE, guesses={}, **PNG)
    assert {r["match"] for r in again["rows"]} == {"duplicate"}
    assert again["seen_before"] == {"kind": "content", "file_name": "", "lines": 5}
    added = await client.post(f"/api/imports/{again['id']}/add", json={})
    assert added.json() == {"added": 0, "already": 0}
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    assert len(listed) == 5


async def test_two_imports_of_one_statement_waiting_at_once_add_it_once(
    client, me, ai, mid_december
):
    pdf = await _read(client, ai)
    screenshot = await _read(client, ai, markdown=SCREENSHOT_TABLE, guesses={}, **PNG)
    assert screenshot["seen_before"] is None  # nothing was on record yet
    await client.post(f"/api/imports/{pdf['id']}/add", json={})
    added = await client.post(f"/api/imports/{screenshot['id']}/add", json={})
    assert added.json() == {"added": 0, "already": 5}


async def test_the_same_file_twice_while_the_first_waits_says_so(client, me, ai, mid_december):
    await _read(client, ai)
    second = await _read(client, ai)
    assert second["seen_before"] == {"kind": "pending", "file_name": "resumen dic.pdf", "lines": 0}


async def test_nothing_about_a_statement_is_stored_or_logged(
    client, me, ai, db_session, caplog, mid_december
):
    caplog.set_level(logging.DEBUG)
    item = await _read(client, ai)
    await client.post(f"/api/imports/{item['id']}/add", json={})
    tables = await db_session.run_sync(lambda sync: inspect(sync.connection()).get_table_names())
    assert not [t for t in tables if "import" in t or "statement" in t]
    after = (await client.get(f"/api/imports/{item['id']}")).json()
    assert (after["status"], after["markdown"], after["rows"]) == ("added", "", [])
    logged = caplog.text
    for secret in ("COTO CICSA", "NOLAGASTROPUB", "68.400", "A gastropub", "| Date |"):
        assert secret not in logged
    columns = await db_session.execute(
        text("SELECT column_name FROM information_schema.columns WHERE table_schema = 'public'")
    )
    assert not {"markdown", "file"} & {c for (c,) in columns}


async def test_reading_waits_for_zero_data_retention_to_be_confirmed(client, ai, mid_december):
    await client.post("/api/auth/dev-login", json={"email": "nozdr@example.com"})
    await client.put("/api/ai/key", json={"api_key": "sk-ant-test-1234"})
    failed = await _read(client, ai)
    assert (failed["status"], failed["error_code"]) == ("failed", "ai_zdr_unconfirmed")
    assert ai.sources == []
    await client.put("/api/ai", json={"zdr_confirmed": True})
    assert (await _read(client, ai))["status"] == "ready"


async def test_a_csv_with_known_columns_is_read_without_the_ai_reading_it(
    client, me, ai, mid_december
):
    csv = 'Fecha,Detalle,Importe\n01/12/2026,FARMACITY 215,"12.400,00"\n'
    item = await _read(client, ai, data=csv.encode(), media_type="text/csv", name="movs.csv")
    assert (item["status"], item["how"]) == ("ready", "table")
    assert [kind for kind, _, _ in ai.calls] == ["guess", "assist"]


async def test_without_a_key_a_csv_still_imports_with_merchants_left_for_you(
    client, ai, mid_december
):
    await client.post("/api/auth/dev-login", json={"email": "nokey@example.com"})
    csv = 'Fecha,Detalle,Importe\n01/12/2026,FARMACITY 215,"12.400,00"\n'
    item = await _read(client, ai, data=csv.encode(), media_type="text/csv", name="movs.csv")
    assert (item["status"], item["notice"]) == ("ready", "ai_not_configured")
    assert item["rows"][0]["match"] == "unknown" and ai.calls == []


async def test_a_protected_pdf_asks_for_its_password(client, me, ai, mid_december):
    locked = encrypted(PDF, "30111222")
    assert (await _read(client, ai, data=locked))["error_code"] == "pdf_password_needed"
    assert (await _read(client, ai, data=locked, password="0000"))[
        "error_code"
    ] == "pdf_password_wrong"
    assert (await _read(client, ai, data=locked, password="30111222"))["status"] == "ready"


async def test_a_scan_goes_to_vision(client, me, ai, mid_december):
    from tests.files import scanned_pdf  # pylint: disable=import-outside-toplevel

    item = await _read(client, ai, data=scanned_pdf())
    assert item["how"] == "vision" and isinstance(ai.sources[0], Document)


async def test_provider_errors_and_unreadable_answers_fail_with_their_codes(
    client, me, ai, mid_december
):
    ai.error = AiKeyRejected("401")
    assert (await _read(client, ai))["error_code"] == "ai_key_rejected"
    ai.error = None
    assert (await _read(client, ai, markdown="Sorry, too blurry."))[
        "error_code"
    ] == "statement_unreadable"


async def test_files_are_checked_and_imports_are_limited(client, me, ai, monkeypatch, mid_december):
    refused = await _upload(client, b"ID3", "audio/mpeg", "song.mp3")
    assert refused.status_code == 415
    monkeypatch.setattr("dependencies.settings.ai_max_file_mb", 1)
    assert (
        await _upload(client, b"x" * (1024 * 1024 + 1), "image/png", "big.png")
    ).status_code == 413
    ai.markdown = TABLE
    for _ in range(5):
        await _upload(client)
    too_many = await _upload(client)
    assert too_many.status_code == 429 and too_many.json()["detail"]["code"] == "too_many_imports"


async def test_an_import_is_added_once_discarded_once_and_its_purchases_stay(
    client, me, ai, mid_december
):
    item = await _read(client, ai)
    assert (await client.post(f"/api/imports/{item['id']}/add", json={"skip": [0]})).json() == {
        "added": 4,
        "already": 0,
    }
    again = await client.post(f"/api/imports/{item['id']}/add", json={})
    assert again.status_code == 409
    assert (await client.delete(f"/api/imports/{item['id']}")).status_code == 204
    assert (await client.delete(f"/api/imports/{item['id']}")).status_code == 404
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    assert len(listed) == 4 and {i["descriptor"] for i in listed} >= {"CURSOR, AI POWERED IDE"}


async def test_the_nerd_view_shows_every_call_word_for_word_until_the_import_is_added(
    client, me, ai, mid_december
):
    item = await _read(client, ai)
    response = await client.get(f"/api/imports/{item['id']}/inferences")
    calls = response.json()
    assert [c["job"] for c in calls] == ["reading", "merchants", "assistant"]
    reading = calls[0]
    assert (reading["model"], reading["effort"], reading["key_source"]) == (
        "claude-haiku-5-5",
        "low",
        "yours",
    )
    assert reading["response"] == TABLE and "You copy" in reading["request"]["system"]
    assert (reading["input_tokens"], reading["stop_reason"]) == (12_000, "end_turn")
    assert "sk-ant-test-0000-abcd" not in response.text
    await client.post(f"/api/imports/{item['id']}/add", json={})
    assert (await client.get(f"/api/imports/{item['id']}/inferences")).json() == []


async def test_someone_elses_import_is_not_found(client, other_client, me, ai, mid_december):
    item = await _read(client, ai)
    await other_client.post("/api/auth/dev-login", json={"email": "other@example.com"})
    assert (await other_client.get(f"/api/imports/{item['id']}")).status_code == 404
    assert (await other_client.post(f"/api/imports/{item['id']}/add", json={})).status_code == 404
    assert (await other_client.get(f"/api/imports/{item['id']}/inferences")).status_code == 404


async def test_logging_out_forgets_imports_still_waiting(client, me, ai, mid_december):
    item = await _read(client, ai)
    await client.post("/api/auth/logout")
    await client.post("/api/auth/dev-login", json={"email": "gabi@example.com"})
    assert (await client.get(f"/api/imports/{item['id']}")).status_code == 404


DELIVERY = """| Date | Description | Cur | Amount | Kind |
|---|---|---|---|---|
| 2026-12-02 | RAPPI*MARKET | ARS | 40.000,00 | purchase |
| 2026-12-03 | RAPPI*BURGERS JOE | ARS | 25.000,00 | purchase |
| 2026-12-04 | RAPPI*PROPINA | ARS | 900,00 | purchase |
| 2026-12-05 | MERPAGO*TECNOSHOP 02/06 | ARS | 50.000,00 | installment |
| 2026-12-06 | MERPAGO*FIBRA 11/26 | ARS | 30.000,00 | purchase |
"""
DELIVERY_GUESSES = {
    "RAPPI*MARKET": ("Rappi", "groceries", 92, "A supermarket order through Rappi."),
    "RAPPI*BURGERS JOE": ("Rappi", "dining", 94, "A restaurant order through Rappi."),
    "RAPPI*PROPINA": ("Rappi", "dining", 90, "A tip for a delivery."),
    "MERPAGO*TECNOSHOP 02/06": ("Tecnoshop", "shopping", 91, "An electronics store."),
    "MERPAGO*FIBRA 11/26": ("Fibra", "home", 93, "Internet bill for November 2026."),
}


async def test_one_delivery_app_files_each_order_by_what_was_bought_and_remembers_it(
    client, me, ai, mid_december
):
    item = await _read(client, ai, markdown=DELIVERY, guesses=DELIVERY_GUESSES)
    assert [(r["name"], r["category"]) for r in item["rows"][:3]] == [
        ("Rappi", "groceries"),
        ("Rappi", "dining"),
        ("Rappi", "dining"),
    ]
    await client.post(f"/api/imports/{item['id']}/add", json={})
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    by_descriptor = {i["descriptor"]: i["category"] for i in listed}
    assert by_descriptor["RAPPI*MARKET"] == "groceries"
    assert by_descriptor["RAPPI*BURGERS JOE"] == "dining"
    [rappi] = [
        m for m in (await client.get("/api/merchants")).json()["known"] if m["name"] == "Rappi"
    ]
    assert len(rappi["descriptors"]) == 3
    # The next statement: the market order is remembered, a new restaurant joins Rappi as dining.
    again = DELIVERY.replace(
        "2026-12-02 | RAPPI*MARKET | ARS | 40.000,00", "2026-12-09 | RAPPI*MARKET | ARS | 41.000,00"
    )
    again = again.replace(
        "2026-12-03 | RAPPI*BURGERS JOE | ARS | 25.000,00",
        "2026-12-10 | RAPPI*PIZZA NAPOLI | ARS | 18.500,00",
    )
    guesses = {"RAPPI*PIZZA NAPOLI": ("Rappi", "dining", 93, "A pizza order through Rappi.")}
    second = await _read(client, ai, markdown=again, guesses=guesses)
    rows = {r["descriptor"]: (r["match"], r["category"]) for r in second["rows"]}
    assert rows["RAPPI*MARKET"] == ("memory", "groceries")
    assert rows["RAPPI*PIZZA NAPOLI"] == ("name", "dining")


async def test_only_lines_the_model_marked_as_installments_say_which_of_how_many(
    client, me, ai, mid_december
):
    item = await _read(client, ai, markdown=DELIVERY, guesses=DELIVERY_GUESSES)
    rows = {r["descriptor"]: r for r in item["rows"]}
    assert rows["MERPAGO*TECNOSHOP 02/06"]["installment"] == {
        "number": 2,
        "count": 6,
        "left": 4,
        "total_minor": 30_000_000,
    }
    assert rows["MERPAGO*FIBRA 11/26"]["kind"] == "purchase"
    assert rows["MERPAGO*FIBRA 11/26"]["installment"] is None


async def test_a_category_picked_before_adding_is_kept_and_learned(client, me, ai, mid_december):
    item = await _read(client, ai, markdown=DELIVERY, guesses=DELIVERY_GUESSES)
    index = next(r["index"] for r in item["rows"] if r["descriptor"] == "RAPPI*PROPINA")
    added = await client.post(
        f"/api/imports/{item['id']}/add", json={"categories": {index: "shopping"}}
    )
    assert added.status_code == 200
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    assert {i["descriptor"]: i["category"] for i in listed}["RAPPI*PROPINA"] == "shopping"
    bad = await _read(client, ai, markdown=DELIVERY, guesses=DELIVERY_GUESSES)
    refused = await client.post(f"/api/imports/{bad['id']}/add", json={"categories": {0: "nope"}})
    assert refused.json()["detail"]["code"] == "unknown_category"


async def test_reading_again_with_a_note_puts_it_in_the_reading_prompt(
    client, me, ai, mid_december
):
    headers = {
        "Content-Type": "application/pdf",
        "X-File-Name": quote("resumen.pdf"),
        "X-Read-Note": quote("Dates are month first: it's a US statement"),
    }
    ai.markdown, ai.guesses = TABLE, GUESSES
    await client.post("/api/imports", content=PDF, headers=headers)
    [(_, _, system)] = [c for c in ai.calls if c[0] == "read"]
    assert "Dates are month first: it's a US statement" in system


async def test_the_statements_card_picks_the_payment_method_with_its_last_four_digits(
    client, me, ai, mid_december
):
    visa = (await client.post("/api/payment-methods", json={"name": "Visa Galicia 4821"})).json()
    await client.post("/api/payment-methods", json={"name": "Amex 1004"})
    item = await _read(client, ai, markdown="Card: Visa Banco Galicia ending 4821\n\n" + TABLE)
    assert (item["card"], item["payment_method_id"]) == (
        "Visa Banco Galicia ending 4821",
        visa["id"],
    )
    await client.post(f"/api/imports/{item['id']}/add", json={})
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    assert {i["payment_method_id"] for i in listed} == {visa["id"]}

    unknown = await _read(client, ai, markdown="Card: unknown\n" + TABLE.replace("2026", "2025"))
    assert (unknown["card"], unknown["payment_method_id"]) == ("", None)


async def test_naming_a_lines_merchant_teaches_memory_and_past_purchases_follow(
    client, me, ai, db_session, mid_december
):
    first = await _read(client, ai)
    await client.post(f"/api/imports/{first['id']}/add", json={})
    again = "| Date | Description | Cur | Amount | Kind |\n|---|---|---|---|---|\n"
    again += "| 10/12/2026 | ZZZ*MISC 0041 | ARS | 1.300,00 | purchase |\n"
    item = await _read(client, ai, markdown=again)
    assert item["rows"][0]["match"] == "memory"

    changed = await client.patch(
        f"/api/imports/{item['id']}/rows/0",
        json={"merchant_name": "Carrefour Express", "category": "groceries"},
    )
    row = changed.json()["rows"][0]
    assert (row["name"], row["match"], row["category"]) == (
        "Carrefour Express",
        "edited",
        "groceries",
    )
    merchant = (
        await db_session.execute(select(Merchant).where(Merchant.name == "Carrefour Express"))
    ).scalar_one()
    assert (merchant.status, merchant.category) == ("confirmed", "groceries")
    old = await db_session.execute(select(Merchant).where(Merchant.name == "Unknown"))
    assert old.scalar_one_or_none() is None  # nothing was left on it

    await client.post(f"/api/imports/{item['id']}/add", json={})
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    express = [i for i in listed if i["descriptor"] == "ZZZ*MISC 0041"]
    assert [(i["merchant"]["name"], i["category"]) for i in express] == [
        ("Carrefour Express", "groceries")
    ] * 2


async def test_lines_left_out_stay_out_and_notes_go_with_the_purchase(client, me, ai, mid_december):
    item = await _read(client, ai)
    path = f"/api/imports/{item['id']}/rows"
    await client.patch(f"{path}/3", json={"included": False})
    await client.patch(f"{path}/0", json={"note": "Mom's medicine"})
    assert (await client.patch(f"{path}/99", json={"note": "x"})).status_code == 404
    assert (await client.post(f"/api/imports/{item['id']}/add", json={})).json() == {
        "added": 4,
        "already": 0,
    }
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    assert {i["descriptor"]: i["note"] for i in listed}["FARMACITY 215"] == "Mom's medicine"
    assert "ZZZ*MISC 0041" not in {i["descriptor"] for i in listed}
