"""The demo account: six months ending today, with recurring bills and dollar purchases."""

from dependencies import build_demo_seed


async def test_the_demo_seeds_once_and_its_overview_has_every_section(
    client, db_session, ai, mid_december
):
    seed = build_demo_seed(db_session)
    first = await seed.seed()
    assert first.created and first.purchases > 300
    assert not (await seed.seed()).created
    await db_session.commit()
    await client.post("/api/auth/dev-login", json={"email": "demo@example.com"})
    data = (await client.get("/api/overview")).json()
    assert data["months"][0] == "2026-07" and data["total"] > 0
    assert {s["key"] for s in data["charged_in"]} == {"ARS", "USD"}
    assert len(data["recurring"]) >= 8
    memory = (await client.get("/api/merchants")).json()
    assert memory["review"]
    [farmacity] = [m for m in memory["known"] if m["name"] == "Farmacity"]
    assert len(farmacity["descriptors"]) == 3 and farmacity["emoji"] == "💊"
