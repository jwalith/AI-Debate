"""
Unit tests for Concentrate client: slug resolution, message formatting, streaming parsing.
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

# Import after conftest has added backend to path
from services.concentrate_client import ConcentrateClient, CONCENTRATE_MODEL_SLUG


# Use class method for testing - ConcentrateClient._model_for_concentrate is static
def test_model_for_concentrate_auto():
    assert ConcentrateClient._model_for_concentrate("auto") == "auto"


def test_model_for_concentrate_known_slugs():
    assert ConcentrateClient._model_for_concentrate("llama-3.1-8b-instruct") == "llama-3.1-8b-instruct"
    assert ConcentrateClient._model_for_concentrate("mistral-small") == "mistral-small"
    assert ConcentrateClient._model_for_concentrate("gpt-4o-mini") == "gpt-4o-mini"
    assert ConcentrateClient._model_for_concentrate("claude-sonnet-3-7") == "claude-sonnet-3-7"


def test_model_for_concentrate_mistral_7b_remapped():
    """mistral-7b-instruct is not valid; must map to mistral-small."""
    assert ConcentrateClient._model_for_concentrate("mistral-7b-instruct") == "mistral-small"


def test_model_for_concentrate_unknown_passthrough():
    """Unknown slug is passed through (API will reject if invalid)."""
    assert ConcentrateClient._model_for_concentrate("unknown-model-x") == "unknown-model-x"


def test_messages_to_input_single_user():
    """Single user message becomes input string."""
    client = ConcentrateClient()
    messages = [{"role": "user", "content": "Hello"}]
    assert client._messages_to_input(messages) == "user: Hello"


def test_messages_to_input_multiple():
    """Multiple messages concatenated."""
    client = ConcentrateClient()
    messages = [
        {"role": "user", "content": "First"},
        {"role": "assistant", "content": "Ok"},
        {"role": "user", "content": "Second"},
    ]
    out = client._messages_to_input(messages)
    assert "First" in out
    assert "Second" in out


def test_messages_to_input_empty():
    client = ConcentrateClient()
    assert client._messages_to_input([]) == ""


def test_chat_completion_yields_content_on_delta():
    """When mock HTTP returns SSE with response.output_text.delta, we yield content."""
    import asyncio
    client = ConcentrateClient()
    # Mock stream response: two delta lines then completed
    async def fake_aiter_lines():
        yield "data: " + json.dumps({"type": "response.output_text.delta", "delta": "Hello"})
        yield "data: " + json.dumps({"type": "response.output_text.delta", "delta": " world"})
        yield "data: " + json.dumps({"type": "response.completed", "response": {"usage": {"input_tokens": 1, "output_tokens": 2}}})

    class FakeStreamContext:
        async def __aenter__(self):
            self.response = MagicMock()
            self.response.status_code = 200
            self.response.headers = {}
            self.response.aiter_lines = lambda: fake_aiter_lines()
            return self.response

        async def __aexit__(self, *args):
            return None

    client.client.stream = MagicMock(return_value=FakeStreamContext())

    async def collect():
        chunks = []
        async for chunk in client.chat_completion(
            model="llama-3.1-8b-instruct",
            messages=[{"role": "user", "content": "Hi"}],
            stream=True,
        ):
            chunks.append(chunk)
        return chunks

    chunks = asyncio.run(collect())

    content_chunks = [c for c in chunks if c.get("type") == "content"]
    assert len(content_chunks) >= 1
    assert any("Hello" in str(c.get("content", "")) for c in content_chunks)
    done = [c for c in chunks if c.get("type") == "done"]
    assert len(done) == 1
    assert "Hello world" in done[0].get("content", "")
