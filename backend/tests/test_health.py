from fastapi.testclient import TestClient


def test_health_returns_ok():
    from app.main import app
    r = TestClient(app).get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
