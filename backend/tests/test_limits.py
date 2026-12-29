from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_cors_allows_local_frontend_only():
    ok = client.get("/health", headers={"Origin": "http://localhost:53122"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:53122"
    for origin in ("https://evil.example", "http://localhost.evil.example"):
        response = client.get("/health", headers={"Origin": origin})
        assert "access-control-allow-origin" not in response.headers


def test_oversized_text_and_title_are_rejected():
    big = client.post("/api/documents/upload", data={"title": "t", "text": "word " * 50_000})
    assert big.status_code == 413
    long_title = client.post("/api/documents/upload", data={"title": "t" * 121, "text": "word " * 30})
    assert long_title.status_code == 400
