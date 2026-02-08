"""
Tests for debate engine: argument generation, no-contest when no arguments, event shape.
"""
import asyncio
from unittest.mock import AsyncMock

from models.debate import Argument, Position, Round, RoundType
from services.debate_engine import NO_RESPONSE_PLACEHOLDER, DebateEngine, _has_no_valid_arguments


async def _fake_chat_content_only(model, messages, stream=True, **kwargs):
    """Fake client.chat_completion that yields content then done."""
    yield {"type": "content", "content": "Fake argument text.", "metrics": {}}
    yield {"type": "done", "content": "Fake argument text.", "metrics": {"request_id": "x", "total_time": 100}}


async def _fake_chat_error_only(model, messages, stream=True, **kwargs):
    """Fake client.chat_completion that yields error (no content)."""
    yield {"type": "error", "metrics": {"error_message": "Bad Request", "request_id": "y"}}


def test_has_no_valid_arguments_all_placeholder():
    """When all round contents are placeholder, _has_no_valid_arguments is True."""
    r = Round(
        round_number=1,
        round_type=RoundType.OPENING,
        pro_argument=Argument(position=Position.PRO, model="x", content=NO_RESPONSE_PLACEHOLDER, round_type=RoundType.OPENING),
        con_argument=Argument(position=Position.CON, model="y", content=NO_RESPONSE_PLACEHOLDER, round_type=RoundType.OPENING),
    )
    assert _has_no_valid_arguments([r]) is True


def test_has_no_valid_arguments_one_real():
    """When at least one argument has real content, _has_no_valid_arguments is False."""
    r = Round(
        round_number=1,
        round_type=RoundType.OPENING,
        pro_argument=Argument(position=Position.PRO, model="x", content="Real text", round_type=RoundType.OPENING),
        con_argument=Argument(position=Position.CON, model="y", content=NO_RESPONSE_PLACEHOLDER, round_type=RoundType.OPENING),
    )
    assert _has_no_valid_arguments([r]) is False


def test_generate_argument_returns_content_when_client_yields_content():
    """When client yields content + done, argument has that content (not placeholder)."""
    engine = DebateEngine()
    engine.client.chat_completion = _fake_chat_content_only
    engine.debuglens = AsyncMock()
    engine.debuglens.log_request = AsyncMock()
    arg = asyncio.run(engine._generate_argument(
            debate_id="test-id",
            topic="Test topic",
            position=Position.PRO,
            round_number=1,
            round_type=RoundType.OPENING,
            context={"pro_args": [], "con_args": []},
        ))
    assert arg.content == "Fake argument text."
    assert NO_RESPONSE_PLACEHOLDER not in arg.content


def test_generate_argument_returns_placeholder_when_client_yields_error():
    """When client yields only error, argument content is the placeholder."""
    engine = DebateEngine()
    engine.client.chat_completion = _fake_chat_error_only
    engine.debuglens = AsyncMock()
    engine.debuglens.log_request = AsyncMock()
    arg = asyncio.run(engine._generate_argument(
            debate_id="test-id",
            topic="Test topic",
            position=Position.CON,
            round_number=1,
            round_type=RoundType.OPENING,
            context={"pro_args": [], "con_args": []},
        ))
    assert arg.content == NO_RESPONSE_PLACEHOLDER


def test_fake_chat_has_done_metrics():
    """Fake chat_completion yields done with metrics so log_request receives them."""
    engine = DebateEngine()
    engine.client.chat_completion = _fake_chat_content_only
    engine.debuglens = AsyncMock()
    engine.debuglens.log_request = AsyncMock()
    arg = asyncio.run(engine._generate_argument(
        debate_id="test-id",
        topic="Test topic",
        position=Position.PRO,
        round_number=1,
        round_type=RoundType.OPENING,
        context={"pro_args": [], "con_args": []},
    ))
    assert arg.latency_ms == 100
    engine.debuglens.log_request.assert_awaited_once()
