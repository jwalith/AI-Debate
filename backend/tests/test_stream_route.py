"""
Tests for stream route: SSE format, debate not found.
"""
import pytest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient

# Import app after path is set
from main import app
from routes.debate import active_debates


@pytest.fixture
def client():
    return TestClient(app)


def test_stream_debate_404_when_not_found(client):
    """GET /api/debate/{id}/stream returns 404 when debate_id not in active_debates."""
    resp = client.get("/api/debate/nonexistent-id-12345/stream")
    assert resp.status_code == 404


async def _fake_run_debate(debate_id, topic):
    """Fake engine.run_debate that yields one event then stops."""
    yield {"type": "debate_start", "debate_id": debate_id, "topic": topic}
    yield {"type": "round_start", "round": 1, "round_type": "opening"}


def test_stream_debate_returns_sse_when_found(client):
    """When debate exists and engine is mocked, stream returns 200 and SSE content-type."""
    debate_id = "test-stream-debate-id-xyz"
    active_debates[debate_id] = {"topic": "Test topic", "status": "pending"}
    try:
        with patch("routes.stream.DebateEngine") as MockEngine:
            mock_engine = MockEngine.return_value
            mock_engine.run_debate = _fake_run_debate
            resp = client.get(f"/api/debate/{debate_id}/stream")
            assert resp.status_code == 200
            assert "text/event-stream" in resp.headers.get("content-type", "")
            text = resp.text or ""
            assert "data:" in text
    finally:
        active_debates.pop(debate_id, None)
