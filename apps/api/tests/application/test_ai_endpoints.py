"""AI settings: Haiku only, the key sealed and never returned, ZDR before any statement, and
what it all cost."""

from sqlalchemy import select

from db.tables.ai_settings import AiSettings
from dependencies import get_ai_gateways
from main import app
from tests.application.conftest import FakeGateway


async def test_a_saved_key_is_encrypted_only_its_hint_returns_and_it_needs_zdr_again(
    client, ai, db_session
):
    await client.post("/api/auth/dev-login", json={"email": "gabi@example.com"})
    assert (await client.get("/api/ai")).json()["key_source"] == "none"
    saved = (await client.put("/api/ai/key", json={"api_key": "sk-ant-secret-wxyz"})).json()
    assert (saved["key_source"], saved["key_hint"], saved["zdr_ok"]) == ("yours", "wxyz", False)
    confirmed = (await client.put("/api/ai", json={"zdr_confirmed": True})).json()
    assert confirmed["zdr_ok"] is True
    row = (await db_session.execute(select(AiSettings))).scalar_one()
    assert "sk-ant" not in (row.api_key_encrypted or "")
    replaced = (await client.put("/api/ai/key", json={"api_key": "sk-ant-other-key-1"})).json()
    assert replaced["zdr_confirmed"] is False
    assert (await client.delete("/api/ai/key")).json()["key_source"] == "none"


async def test_anthropic_offers_only_haiku_and_nothing_else_can_be_picked(client, me, ai):
    catalog = (await client.get("/api/catalog")).json()
    [anthropic] = catalog["providers"]
    assert [m["id"] for m in anthropic["models"]] == ["claude-haiku-5-5"]
    assert anthropic["default_model"] == "claude-haiku-5-5" and catalog["require_zdr"] is True
    assert (await client.get("/api/ai")).json()["model"] == "claude-haiku-5-5"
    assert (await client.put("/api/ai", json={"reading_model": "x"})).status_code == 422
    other = await client.put("/api/ai", json={"model": "claude-opus-5-5"})
    assert other.json()["detail"]["code"] == "unknown_model"
    await client.post("/api/ai/check")
    assert [call.model for _, call, _ in ai.calls] == ["claude-haiku-5-5"]


async def test_the_server_key_counts_as_zdr_only_when_the_operator_says_so(client, ai, monkeypatch):
    monkeypatch.setattr("dependencies.settings.anthropic_api_key", "sk-ant-server")
    await client.post("/api/auth/dev-login", json={"email": "gabi@example.com"})
    view = (await client.get("/api/ai")).json()
    assert (view["key_source"], view["zdr_ok"]) == ("server", False)
    monkeypatch.setattr("dependencies.settings.anthropic_key_has_zdr", True)
    assert (await client.get("/api/ai")).json()["zdr_ok"] is True
    assert (await client.post("/api/ai/check")).status_code == 204
    assert ai.calls[0][1].api_key == "sk-ant-server"


async def test_usage_adds_up_tokens_and_dollars_by_month_and_job(client, me, ai, mid_december):
    await client.put("/api/rates/2026-12/ARS", json={"per_usd": "1500"})
    ai.markdown = "| Date | Description | Cur | Amount | Kind |\n|---|---|---|---|---|\n| 02/12/2026 | COTO | ARS | 1.000,00 | purchase |"
    ai.guesses = {"COTO": ("Coto", "groceries", 97, "A supermarket.")}
    for _ in range(2):
        await client.post(
            "/api/imports",
            content=b"img",
            headers={"Content-Type": "image/png", "X-File-Name": "t.png"},
        )
    usage = (await client.get("/api/ai/usage")).json()
    assert usage["model_label"] == "Claude Haiku 5.5"
    # Neither import was added, so the second guesses COTO again: 2 readings, 2 guesses.
    assert usage["this_month"] == {
        "input_tokens": 30_000,
        "output_tokens": 2_400,
        "cost_usd": "0.00420000",
        "calls": 4,
    }
    assert usage["by_job"]["reading"]["calls"] == 2 and usage["by_job"]["merchants"]["calls"] == 2
    assert usage["this_month_main"] == 630  # US$ 0.0042 at 1.500 = $ 6,30
    assert usage["months"][-1]["month"] == "2026-12" and len(usage["months"]) == 6


async def test_the_prompt_preview_marks_what_came_from_the_person(client, me, ai):
    await client.patch("/api/me", json={"city": "Rosario", "about": "Mostly cash."})
    await client.post("/api/ai/rules", json={"text": "YPF is Transport"})
    merchant = (await client.get("/api/ai/prompts/merchant")).json()
    personal = {s["text"] for s in merchant["segments"] if s["personal"]}
    assert {"Rosario", "Mostly cash.", "YPF is Transport", "90%"} <= personal
    reading = (await client.get("/api/ai/prompts/reading")).json()
    assert reading[
        "model"
    ] == "claude-haiku-5-5" and "| Date | Description | Cur | Amount | Kind |" in "".join(
        s["text"] for s in reading["segments"]
    )


async def test_rules_can_be_added_and_removed(client, me, ai):
    rule = (await client.post("/api/ai/rules", json={"text": "DLO* is dLocal"})).json()
    assert [r["text"] for r in (await client.get("/api/ai/rules")).json()] == ["DLO* is dLocal"]
    assert (await client.delete(f"/api/ai/rules/{rule['id']}")).status_code == 204
    assert (await client.delete(f"/api/ai/rules/{rule['id']}")).status_code == 404


async def test_on_bedrock_the_server_key_needs_no_data_retention_and_an_anthropic_key_stays_home(
    client, me, ai, monkeypatch
):
    monkeypatch.setattr("dependencies.settings.ai_provider", "bedrock")
    monkeypatch.setattr("dependencies.settings.bedrock_api_key", "ABSK-server")
    view = (await client.get("/api/ai")).json()
    assert (view["provider"], view["key_source"], view["zdr_ok"]) == ("bedrock", "server", False)
    monkeypatch.setattr("dependencies.settings.bedrock_no_data_retention", True)
    view = (await client.get("/api/ai")).json()
    assert (view["model"], view["zdr_ok"]) == ("anthropic.claude-haiku-5-5", True)
    [bedrock] = (await client.get("/api/catalog")).json()["providers"]
    assert (bedrock["id"], bedrock["server_key_has_zdr"]) == ("bedrock", True)
    ai_gateways = {"bedrock": ai}
    monkeypatch.setitem(app.dependency_overrides, get_ai_gateways, lambda: ai_gateways)
    checked = await client.post("/api/ai/check")
    assert checked.status_code == 204, checked.text
    [(_, call, _)] = [c for c in ai.calls if c[0] == "check"]
    assert (call.api_key, call.model) == ("ABSK-server", "anthropic.claude-haiku-5-5")


async def test_on_google_cloud_the_server_signs_in_and_no_key_can_be_saved(
    client, me, ai, monkeypatch
):
    monkeypatch.setattr("dependencies.settings.ai_provider", "vertex")
    monkeypatch.setattr("dependencies.settings.vertex_project_id", "expenses-made-simple")
    assert (await client.get("/api/ai")).json()["key_source"] == "none"
    monkeypatch.setattr("dependencies.settings.google_credentials", {"type": "service_account"})
    view = (await client.get("/api/ai")).json()
    assert (view["provider"], view["key_source"], view["zdr_ok"]) == ("vertex", "server", False)
    refused = await client.put("/api/ai/key", json={"api_key": "AIza-some-google-key"})
    assert refused.json()["detail"]["code"] == "ai_keys_not_used"
    monkeypatch.setattr("dependencies.settings.vertex_no_data_retention", True)
    assert (await client.get("/api/ai")).json()["zdr_ok"] is True
    [vertex] = (await client.get("/api/catalog")).json()["providers"]
    assert (vertex["takes_keys"], vertex["models"][0]["id"]) == (False, "claude-haiku-5-5")


async def test_on_bedrock_a_person_picks_haiku_kimi_or_glm_and_calls_go_to_its_gateway(
    client, me, ai, monkeypatch
):
    monkeypatch.setattr("dependencies.settings.ai_provider", "bedrock")
    monkeypatch.setattr("dependencies.settings.bedrock_api_key", "ABSK-server")
    monkeypatch.setattr("dependencies.settings.bedrock_no_data_retention", True)
    [bedrock] = (await client.get("/api/catalog")).json()["providers"]
    assert [(m["label"], m["vision"]) for m in bedrock["models"]] == [
        ("Claude Haiku 5.5", True),
        ("Kimi K2.5", True),
        ("GLM 5", False),
    ]
    view = (await client.get("/api/ai")).json()
    assert (view["model"], view["key_source"], view["zdr_ok"]) == (
        "anthropic.claude-haiku-5-5",
        "server",
        True,
    )
    picked = await client.put("/api/ai", json={"model": "moonshotai.kimi-k2.5"})
    assert picked.json()["model"] == "moonshotai.kimi-k2.5"
    assert (await client.put("/api/ai", json={"model": "claude-haiku-5-5"})).status_code == 422
    chat, messages = FakeGateway(), FakeGateway()
    gateways = {"bedrock:chat": chat, "bedrock:anthropic": messages}
    monkeypatch.setitem(app.dependency_overrides, get_ai_gateways, lambda: gateways)
    assert (await client.post("/api/ai/check")).status_code == 204
    assert [(c.api_key, c.model) for _, c, _ in chat.calls] == [
        ("ABSK-server", "moonshotai.kimi-k2.5")
    ]
    assert messages.calls == []
    usage = (await client.get("/api/ai/usage")).json()
    assert (usage["model_label"], float(usage["input_per_mtok"])) == ("Kimi K2.5", 0.60)
