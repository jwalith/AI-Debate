"""
Live Concentrate API tests (require CONCENTRATE_API_KEY in .env and network).
Run with: pytest tests/test_concentrate_live.py -v
Skip with: pytest tests/ -v -m "not live"
"""
import os
import pytest

# Mark all tests in this module as "live" so we can skip when offline
pytestmark = pytest.mark.live


def _has_api_key():
    try:
        from config import get_settings
        k = get_settings().concentrate_api_key
        return bool(k and k.strip())
    except Exception:
        return False


@pytest.fixture(scope="module")
def skip_if_no_key():
    if not _has_api_key():
        pytest.skip("CONCENTRATE_API_KEY not set; skip live API tests")


def test_live_llama_non_streaming(skip_if_no_key):
    """Live: llama-3.1-8b-instruct responds to non-streaming request."""
    from config import get_settings
    from test_concentrate_models import test_model, TEST_PROMPT
    s = get_settings()
    result = test_model("llama-3.1-8b-instruct", s.concentrate_base_url, s.concentrate_api_key)
    assert result["ok"], result.get("data", {}).get("message", result)


def test_live_mistral_non_streaming(skip_if_no_key):
    """Live: mistral-small responds to non-streaming request."""
    from config import get_settings
    from test_concentrate_models import test_model
    s = get_settings()
    result = test_model("mistral-small", s.concentrate_base_url, s.concentrate_api_key)
    assert result["ok"], result.get("data", {}).get("message", result)


def test_live_llama_streaming(skip_if_no_key):
    """Live: llama-3.1-8b-instruct returns SSE deltas (same flow as app)."""
    from config import get_settings
    from test_concentrate_models import test_model_stream
    s = get_settings()
    result = test_model_stream("llama-3.1-8b-instruct", s.concentrate_base_url, s.concentrate_api_key)
    assert result["ok"], result.get("data", {}).get("message", result)
    # May be empty if API returns tool call only; we only assert no HTTP/parse error
    assert result["status_code"] == 200


def test_live_mistral_streaming(skip_if_no_key):
    """Live: mistral-small returns SSE deltas (same flow as app)."""
    from config import get_settings
    from test_concentrate_models import test_model_stream
    s = get_settings()
    result = test_model_stream("mistral-small", s.concentrate_base_url, s.concentrate_api_key)
    assert result["ok"], result.get("data", {}).get("message", result)
    assert result["status_code"] == 200
