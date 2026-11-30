"""Smoke tests against the real MySQL database (run after alembic upgrade + import)."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def uniq(prefix="Test"):
    return f"{prefix} {uuid.uuid4().hex[:8]}"


def test_health_and_docs():
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    assert client.get("/").status_code == 200


def test_stats_has_enough_rows():
    d = client.get("/api/stats").json()
    assert d["total_rows"] >= 2000
    assert len(d["tables"]) >= 12 and min(d["tables"].values()) >= 3


def test_character_crud_cycle():
    name = uniq()
    r = client.post("/api/characters", json={"name": name, "status": "Alive", "height_cm": 170})
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    assert r.json()["slug"]
    assert client.get(f"/api/characters/{cid}").json()["name"] == name
    r = client.put(f"/api/characters/{cid}", json={"status": "Deceased"})
    assert r.status_code == 200 and r.json()["status"] == "Deceased"
    lst = client.get("/api/characters", params={"q": name}).json()
    assert lst["total"] == 1
    assert client.delete(f"/api/characters/{cid}").status_code == 204
    assert client.get(f"/api/characters/{cid}").status_code == 404


def test_organization_episode_membership_crud():
    org = client.post("/api/organizations", json={"name": uniq("Org")})
    assert org.status_code == 201
    oid = org.json()["id"]
    ch = client.post("/api/characters", json={"name": uniq()}).json()
    mb = client.post("/api/memberships", json={"character_id": ch["id"], "organization_id": oid})
    assert mb.status_code == 201
    dup = client.post("/api/memberships", json={"character_id": ch["id"], "organization_id": oid})
    assert dup.status_code == 400 and "UNIQUE" in dup.json()["detail"]
    assert client.get("/api/memberships", params={"organization_id": oid}).json()["total"] == 1
    ep = client.post("/api/episodes", json={"season_id": 1, "episode_number": 999, "title": uniq("Ep"),
                                             "air_date": "2020-01-01"})
    assert ep.status_code == 201
    assert client.put(f"/api/episodes/{ep.json()['id']}", json={"title": "Renamed"}).json()["title"] == "Renamed"
    assert client.delete(f"/api/episodes/{ep.json()['id']}").status_code == 204
    assert client.delete(f"/api/memberships/{mb.json()['id']}").status_code == 204
    assert client.delete(f"/api/characters/{ch['id']}").status_code == 204
    assert client.delete(f"/api/organizations/{oid}").status_code == 204


def test_constraint_violations_return_readable_400():
    r = client.post("/api/characters", json={"name": uniq(), "height_cm": 5})
    assert r.status_code == 400 and "CHECK" in r.json()["detail"] and "height" in r.json()["detail"]
    r = client.post("/api/episodes", json={"season_id": 1, "episode_number": 0, "title": uniq()})
    assert r.status_code == 400 and "CHECK" in r.json()["detail"]
    r = client.post("/api/characters", json={"name": "Eren Yeager"})
    assert r.status_code == 400 and "UNIQUE" in r.json()["detail"]
    r = client.post("/api/episodes", json={"season_id": 1, "episode_number": 1, "title": uniq()})
    assert r.status_code == 400 and "UNIQUE" in r.json()["detail"]


def test_join_report():
    rows = client.get("/api/reports/character-roster", params={"org": "Survey Corps", "limit": 20}).json()
    assert len(rows) > 5 and {"character", "organization", "species", "rank", "titan"} <= set(rows[0])
    titan = client.get("/api/reports/character-roster", params={"titan": "Attack Titan"}).json()
    assert any(r["character"] == "Eren Yeager" for r in titan)


def test_view():
    rows = client.get("/api/views/character-profiles", params={"q": "Eren Yeager"}).json()
    assert rows and rows[0]["episode_appearances"] > 0 and "Attack Titan" in rows[0]["titans_held"]


def test_stored_procedures():
    lineage = client.get("/api/procs/titan-lineage/Attack Titan").json()
    assert [r["character_name"] for r in lineage][-1] == "Eren Yeager"
    assert [r["inheritance_order"] for r in lineage] == sorted(r["inheritance_order"] for r in lineage)
    assert client.get("/api/procs/titan-lineage/Nonexistent Titan").status_code == 404
    eren = client.get("/api/characters", params={"q": "Eren Yeager"}).json()["items"][0]["id"]
    ap = client.get(f"/api/procs/character-appearances/{eren}").json()  # two result sets
    assert len(ap["episodes"]) > 10 and len(ap["chapters"]) > 10
    # connection pool stays healthy after multi-result-set CALLs
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/stats").status_code == 200


def test_sql_validation_for_llm():
    from app import llm
    assert "LIMIT 200" in llm.validate_sql("SELECT name FROM characters")
    assert "LIMIT 5" in llm.validate_sql("SELECT name FROM characters LIMIT 5")
    assert "LIMIT 200" in llm.validate_sql("SELECT name FROM characters LIMIT 5000")
    for bad in ["DROP TABLE characters", "SELECT 1; DELETE FROM characters",
                "UPDATE characters SET name='x'", "SELECT * FROM characters INTO OUTFILE '/tmp/x'"]:
        with pytest.raises(llm.AskError):
            llm.validate_sql(bad)


def test_titan_is_current_filter_detector():
    """Empty-result repair must recognize self-zeroing titan is_current filters."""
    from app import llm
    bad = ("SELECT c.name, COUNT(DISTINCT ti.titan_id) AS n FROM titan_inheritances ti "
           "JOIN characters c ON c.id=ti.character_id WHERE ti.is_current = 1 "
           "GROUP BY c.id HAVING n > 1")
    good = ("SELECT c.name, COUNT(DISTINCT ti.titan_id) AS n FROM titan_inheritances ti "
            "JOIN characters c ON c.id=ti.character_id GROUP BY c.id HAVING n > 1")
    assert llm._filters_titan_is_current(bad) is True
    assert llm._filters_titan_is_current(good) is False
    assert llm._filters_titan_is_current("SELECT name FROM characters WHERE is_current = 1") is False


def test_ask_unanswerable_and_rate_limit(monkeypatch):
    """Ask endpoint returns grounded empty answer; 11th call in a minute is 429. No real LLM."""
    from app import llm
    from app.routers import ask as ask_router

    ask_router._hits.clear()

    def fake_ask(question: str):
        return {"question": question, "sql": "SELECT 'unanswerable' AS note LIMIT 200",
                "columns": ["note"], "rows": [],
                "answer": "The database doesn't contain that information.", "model": "test"}

    monkeypatch.setattr(llm, "ask", fake_ask)
    for i in range(10):
        r = client.post("/api/ask", json={"question": f"unanswerable {i}"})
        assert r.status_code == 200, r.text
        assert "doesn't contain" in r.json()["answer"].lower()
    r = client.post("/api/ask", json={"question": "one too many"})
    assert r.status_code == 429
    assert "Rate limit" in r.json()["detail"]
    ask_router._hits.clear()


def test_readonly_user_cannot_write():
    """aot_ro (READONLY_DATABASE_URL) must be SELECT-only."""
    from sqlalchemy import text
    from app.db import get_readonly_engine

    eng = get_readonly_engine()
    with eng.connect() as c:
        n = c.execute(text("SELECT COUNT(*) FROM characters")).scalar()
        assert n >= 3
        with pytest.raises(Exception) as ei:
            c.execute(text("INSERT INTO ranks (name) VALUES ('ShouldFailRO')"))
            c.commit()
    assert "1142" in str(ei.value) or "denied" in str(ei.value).lower()
