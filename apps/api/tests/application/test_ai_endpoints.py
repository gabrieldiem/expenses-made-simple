"""AI settings: the key is sealed and never returned; models come from the catalog."""

from sqlalchemy import select

from db.tables.ai_settings import AiSettings

CHOICES = {
    "provider": "anthropic",
    "reading_model": "claude-haiku-5-5",
    "merchant_model": "claude-sonnet-5-5",
    "ask_below": 85,
}


async def test_a_saved_key_is_encrypted_and_only_its_last_four_characters_come_back(
    client, ai, db_session
):
    await client.post("/api/auth/dev-login", json={"email": "gabi@example.com"})
    assert (await client.get("/api/ai")).json()["key_source"] == "none"
    saved = (await client.put("/api/ai/key", json={"api_key": "sk-ant-secret-wxyz"})).json()
    assert (saved["key_source"], saved["key_hint"]) == ("yours", "wxyz")
    row = (await db_session.execute(select(AiSettings))).scalar_one()
    assert "sk-ant" not in (row.api_key_encrypted or "")
    forgotten = (await client.delete("/api/ai/key")).json()
    assert forgotten["key_source"] == "none"


async def test_the_server_key_is_used_by_people_without_their_own(client, ai, monkeypatch):
    monkeypatch.setattr("dependencies.settings.anthropic_api_key", "sk-ant-server")
    await client.post("/api/auth/dev-login", json={"email": "gabi@example.com"})
    assert (await client.get("/api/ai")).json()["key_source"] == "server"
    assert (await client.post("/api/ai/check")).status_code == 204
    assert ai.calls[0][1].api_key == "sk-ant-server"


async def test_models_and_threshold_are_chosen_from_the_catalog(client, me, ai):
    chosen = (await client.put("/api/ai", json=CHOICES)).json()
    assert (chosen["merchant_model"], chosen["ask_below"]) == ("claude-sonnet-5-5", 85)
    await client.post("/api/ai/check")
    assert [(c.model, c.fallbacks) for _, c, _ in ai.calls] == [
        ("claude-haiku-5-5", False),
        ("claude-sonnet-5-5", True),
    ]
    bad = await client.put("/api/ai", json={**CHOICES, "reading_model": "gpt-luna"})
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "unknown_model"


async def test_the_prompt_preview_marks_what_came_from_the_person(client, me, ai):
    await client.patch("/api/me", json={"city": "Rosario", "about": "Mostly cash."})
    await client.post("/api/ai/rules", json={"text": "YPF is Transport"})
    merchant = (await client.get("/api/ai/prompts/merchant")).json()
    personal = {s["text"] for s in merchant["segments"] if s["personal"]}
    assert {"Rosario", "Mostly cash.", "YPF is Transport", "90%"} <= personal
    reading = (await client.get("/api/ai/prompts/reading")).json()
    assert reading["model"] == "claude-haiku-5-5" and reading["characters"] > 300


async def test_rules_can_be_added_and_removed(client, me, ai):
    rule = (await client.post("/api/ai/rules", json={"text": "DLO* is dLocal"})).json()
    assert [r["text"] for r in (await client.get("/api/ai/rules")).json()] == ["DLO* is dLocal"]
    assert (await client.delete(f"/api/ai/rules/{rule['id']}")).status_code == 204
    assert (await client.delete(f"/api/ai/rules/{rule['id']}")).status_code == 404
