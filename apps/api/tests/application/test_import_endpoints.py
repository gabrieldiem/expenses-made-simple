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
    assert item["usage"] == {
        "input_tokens": 15_000,
        "output_tokens": 1_200,
        "cost_usd": "0.00210000",
    }


async def test_two_store_ids_guessed_as_one_merchant_become_one_merchant_with_two_descriptors(
    client, me, ai, db_session, mid_december
):
    item = await _read(client, ai)
    assert (await client.post(f"/api/imports/{item['id']}/add", json={})).json() == {"added": 5}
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
    assert [kind for kind, _, _ in ai.calls] == ["guess"]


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
        "added": 4
    }
    again = await client.post(f"/api/imports/{item['id']}/add", json={})
    assert again.status_code == 409
    assert (await client.delete(f"/api/imports/{item['id']}")).status_code == 204
    assert (await client.delete(f"/api/imports/{item['id']}")).status_code == 404
    listed = (await client.get("/api/transactions?month=2026-12")).json()["items"]
    assert len(listed) == 4 and {i["descriptor"] for i in listed} >= {"CURSOR, AI POWERED IDE"}


async def test_someone_elses_import_is_not_found(client, other_client, me, ai, mid_december):
    item = await _read(client, ai)
    await other_client.post("/api/auth/dev-login", json={"email": "other@example.com"})
    assert (await other_client.get(f"/api/imports/{item['id']}")).status_code == 404
    assert (await other_client.post(f"/api/imports/{item['id']}/add", json={})).status_code == 404


async def test_logging_out_forgets_imports_still_waiting(client, me, ai, mid_december):
    item = await _read(client, ai)
    await client.post("/api/auth/logout")
    await client.post("/api/auth/dev-login", json={"email": "gabi@example.com"})
    assert (await client.get(f"/api/imports/{item['id']}")).status_code == 404


async def test_a_text_only_model_refuses_a_scan_before_sending_it(client, me, ai, monkeypatch):
    from tests.files import scanned_pdf  # pylint: disable=import-outside-toplevel

    monkeypatch.setattr("dependencies.settings.ai_provider", "bedrock")
    monkeypatch.setattr("dependencies.settings.bedrock_api_key", "ABSK-server")
    monkeypatch.setattr("dependencies.settings.bedrock_no_data_retention", True)
    await client.put("/api/ai", json={"model": "zai.glm-5"})
    item = await _read(client, ai, data=scanned_pdf())
    assert (item["status"], item["error_code"]) == ("failed", "model_reads_text_only")
    assert ai.sources == []
