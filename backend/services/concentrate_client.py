"""
Concentrate API client with comprehensive instrumentation for DebugLens.
Tracks latency, streaming metrics, tool calls, and errors.
"""
import httpx
import json
import time
import uuid
from typing import Optional, Dict, List, AsyncGenerator, Any
from config import get_settings
from utils.concentrate_feedback_log import log_error as log_concentrate_error


# Concentrate API: body/model must be one of the slugs in Create Response docs.
# See https://docs.concentrate.ai/api-reference/endpoint/create-response (Body -> model).
# Do NOT add slugs that are not in that enum – API returns 400 "body/model Invalid input".
CONCENTRATE_MODEL_SLUG = {
    # OpenAI (from docs enum)
    "gpt-4": "gpt-4o",
    "gpt-4o": "gpt-4o",
    "gpt-4.1": "gpt-4.1",
    "gpt-4o-mini": "gpt-4o-mini",
    # Anthropic
    "claude-3-5-sonnet-20241022": "claude-sonnet-3-7",
    "claude-sonnet-3-7": "claude-sonnet-3-7",
    "claude-sonnet-4": "claude-sonnet-4",
    "claude-opus-4-5": "claude-opus-4-5",
    "claude-haiku-3-5": "claude-haiku-3-5",
    # Llama (exact slugs from docs)
    "llama-3.1-8b-instruct": "llama-3.1-8b-instruct",
    "llama-3.2-3b-instruct": "llama-3.2-3b-instruct",
    "llama-3.2-1b-instruct": "llama-3.2-1b-instruct",
    # Mistral – only these are in docs; mistral-7b-instruct is NOT valid
    "mistral-7b-instruct": "mistral-small",
    "mistral-small": "mistral-small",
    "mistral-medium": "mistral-medium",
    "mistral-small-24b": "mistral-small-24b",
    # DeepSeek (docs: deepseek-r1-distill-32b)
    "deepseek-r1-distill-32b": "deepseek-r1-distill-32b",
    "deepseek-r1-distill": "deepseek-r1-distill-32b",
    # Google (use docs slugs if we add later)
    "gemini-2.5-flash": "gemini-2.5-flash",
    "gemini-2.5-pro": "gemini-2.5-pro",
}


def _extract_display_text(content: str) -> str:
    """
    If content looks like JSON (e.g. Llama returns {"name": "...", "parameters": {"argument": "..."}}),
    extract the human-readable text so we show plain argument, not raw JSON.
    """
    if not content or not content.strip():
        return content
    s = content.strip()
    if not s.startswith("{"):
        return content
    try:
        obj = json.loads(content)
        if not isinstance(obj, dict):
            return content
        # Prefer parameters.argument (Llama debate tool style), then argument, text, content
        params = obj.get("parameters")
        if isinstance(params, dict):
            text = params.get("argument") or params.get("text") or params.get("content")
            if isinstance(text, str) and text.strip():
                return text.strip()
        for key in ("argument", "text", "content"):
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    except (json.JSONDecodeError, TypeError):
        pass
    return content


class ConcentrateClient:
    """
    Instrumented async client for Concentrate AI API.
    Tracks all metrics for DebugLens monitoring.
    """

    def __init__(self):
        self.settings = get_settings()
        self.base_url = self.settings.concentrate_base_url
        self.api_key = self.settings.concentrate_api_key
        self.client = httpx.AsyncClient(timeout=30.0)

        # Headers for all requests
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _model_for_concentrate(model: str) -> str:
        """Use Concentrate's slug from GET /v1/models/. 'auto' unchanged."""
        if model == "auto":
            return model
        return CONCENTRATE_MODEL_SLUG.get(model, model)

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()

    def _messages_to_input(self, messages: List[Dict[str, str]]):
        """
        Build Concentrate 'input'. Docs: string (plain text) or array of {role, content}.
        Array was returning input_tokens: 0 for Mistral; use plain string for single user message.
        """
        if not messages:
            return ""
        content = (messages[-1].get("content") or "").strip()
        # Single user message: send as plain string (Concentrate docs example: "What is the capital of France?")
        if len(messages) == 1 and (messages[0].get("role") == "user" or not messages[0].get("role")):
            return content
        # Multiple messages: send as array so conversation is clear
        return [{"role": m.get("role", "user"), "content": (m.get("content") or "").strip()} for m in messages if (m.get("content") or "").strip()]

    async def chat_completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        stream: bool = True,
        tools: Optional[List[Dict]] = None,
        tool_choice: str = "auto",
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Call Concentrate Responses API (POST /v1/responses) with streaming.
        Uses Concentrate request format: model, input (string), stream.
        Yields metrics dictionaries with timing, streaming, and content data.
        """
        request_id = str(uuid.uuid4())
        start_time = time.time()
        input_payload = self._messages_to_input(messages)
        model_id = self._model_for_concentrate(model)
        if isinstance(input_payload, list):
            prompt_word_count = sum(len((m.get("content") or "").split()) for m in input_payload)
        else:
            prompt_word_count = len((input_payload or "").split())

        # Concentrate API: https://docs.concentrate.ai – POST /v1/responses; do not send max_tokens (unrecognized)
        payload = {
            "model": model_id,
            "input": input_payload,
            "stream": stream,
            "temperature": temperature,
        }
        # max_tokens: Concentrate returns 400 "Unrecognized key: max_tokens" – omit from request
        # Tools: Concentrate has Tool Calling but different format; omit for now to get 200 + text

        metrics = {
            "request_id": request_id,
            "model": model,
            "start_time": start_time,
            "ttfb": None,
            "chunk_count": 0,
            "chunk_delays": [],
            "chunk_sizes": [],
            "tool_calls": [],
            "error_occurred": False,
            "tokens_prompt": prompt_word_count,
            "tokens_completion": 0,
        }
        content_buffer = ""
        tool_calls_buffer = []

        # Non-streaming works (input_tokens > 0, output with text). Streaming returns empty.
        # Use non-streaming and yield one content + done so the app gets text.
        use_non_streaming = True
        if use_non_streaming:
            payload["stream"] = False
            try:
                resp = await self.client.post(
                    f"{self.base_url.rstrip('/')}/v1/responses",
                    headers=self.headers,
                    json=payload,
                )
                if resp.status_code != 200:
                    metrics["error_occurred"] = True
                    metrics["http_status"] = resp.status_code
                    metrics["error_message"] = resp.text[:500] if resp.text else ""
                    try:
                        log_concentrate_error(model=model, http_status=resp.status_code, error_message=metrics["error_message"])
                    except Exception:
                        pass
                    yield {"type": "error", "metrics": metrics}
                    return
                data = resp.json()
                usage = data.get("usage") or {}
                metrics["http_status"] = 200
                metrics["tokens_prompt"] = usage.get("input_tokens") or prompt_word_count
                metrics["tokens_completion"] = usage.get("output_tokens") or 0
                metrics["ttfb"] = int((time.time() - start_time) * 1000)
                metrics["total_time"] = metrics["ttfb"]
                metrics["response_length"] = 0
                for item in data.get("output") or []:
                    if isinstance(item, dict):
                        for c in (item.get("content") or []):
                            if isinstance(c, dict) and c.get("type") == "output_text":
                                content_buffer += (c.get("text") or "")
                # Llama sometimes returns JSON (e.g. {"name": "...", "parameters": {"argument": "..."}}); show plain text
                content_buffer = _extract_display_text(content_buffer)
                metrics["response_length"] = len(content_buffer)
                total_tokens = metrics["tokens_prompt"] + metrics["tokens_completion"]
                metrics["estimated_cost"] = (total_tokens / 1000) * 0.01
                if content_buffer:
                    yield {"type": "content", "content": content_buffer, "metrics": metrics.copy()}
                yield {"type": "done", "content": content_buffer, "metrics": metrics}
                return
            except Exception as e:
                metrics["error_occurred"] = True
                metrics["error_type"] = "request_error"
                metrics["error_message"] = str(e)
                try:
                    log_concentrate_error(model=model, error_type="request_error", error_message=str(e))
                except Exception:
                    pass
                yield {"type": "error", "metrics": metrics}
                return

        last_chunk_time = start_time
        payload["stream"] = True
        try:
            async with self.client.stream(
                "POST",
                f"{self.base_url.rstrip('/')}/v1/responses",
                headers=self.headers,
                json=payload,
            ) as response:
                if response.status_code != 200:
                    metrics["error_occurred"] = True
                    metrics["http_status"] = response.status_code
                    error_text = await response.aread()
                    metrics["error_message"] = error_text.decode()
                    try:
                        extra = {}
                        if "body/model" in (metrics.get("error_message") or ""):
                            extra["model_sent_to_api"] = model_id
                        log_concentrate_error(
                            model=model,
                            http_status=response.status_code,
                            error_message=metrics["error_message"],
                            metrics={**metrics, **extra} if extra else metrics,
                        )
                    except Exception:
                        pass
                    yield {"type": "error", "metrics": metrics}
                    return

                metrics["http_status"] = 200
                if "x-ratelimit-remaining" in response.headers:
                    metrics["ratelimit_remaining"] = int(
                        response.headers["x-ratelimit-remaining"]
                    )
                if "x-ratelimit-reset" in response.headers:
                    metrics["ratelimit_reset"] = int(response.headers["x-ratelimit-reset"])

                # Concentrate SSE: type "response.output_text.delta" has "delta"; "response.completed" has usage
                async for line in response.aiter_lines():
                    if not line or not line.strip():
                        continue
                    if not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        event = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

                    current_time = time.time()
                    if metrics["ttfb"] is None:
                        metrics["ttfb"] = int((current_time - start_time) * 1000)
                    chunk_delay = int((current_time - last_chunk_time) * 1000)
                    metrics["chunk_delays"].append(chunk_delay)
                    metrics["chunk_sizes"].append(len(data_str))
                    metrics["chunk_count"] += 1
                    last_chunk_time = current_time

                    event_type = event.get("type", "")
                    if event_type == "response.in_progress":
                        # Some providers send output in in_progress; accumulate text
                        resp = event.get("response") or {}
                        output = resp.get("output") or []
                        for item in output:
                            if not isinstance(item, dict):
                                continue
                            for c in (item.get("content") or item.get("parts") or []):
                                if isinstance(c, dict) and (c.get("type") == "output_text" or "text" in c):
                                    text = (c.get("text") or "").strip()
                                    if text and text not in content_buffer:
                                        content_buffer += text
                                        yield {"type": "content", "content": text, "metrics": metrics.copy()}
                    elif event_type == "response.output_text.delta":
                        delta = event.get("delta") or ""
                        if delta:
                            content_buffer += delta
                            metrics["tokens_completion"] += len(delta.split())
                            yield {"type": "content", "content": delta, "metrics": metrics.copy()}
                    elif event_type == "response.output_text.done":
                        text = event.get("text") or ""
                        if text:
                            content_buffer += text
                            metrics["tokens_completion"] += len(text.split())
                            yield {"type": "content", "content": text, "metrics": metrics.copy()}
                    elif event_type == "response.output_item.done":
                        item = event.get("item") or {}
                        for c in (item.get("content") or []):
                            if isinstance(c, dict) and c.get("type") == "output_text":
                                text = (c.get("text") or "").strip()
                                if text:
                                    content_buffer += text
                                    yield {"type": "content", "content": text, "metrics": metrics.copy()}
                    elif event_type == "response.content_part.done":
                        part = event.get("part") or {}
                        if isinstance(part, dict) and part.get("type") == "output_text":
                            text = (part.get("text") or "").strip()
                            if text:
                                content_buffer += text
                                yield {"type": "content", "content": text, "metrics": metrics.copy()}
                    elif event_type == "response.completed":
                        resp = event.get("response") or {}
                        usage = resp.get("usage") or {}
                        metrics["tokens_prompt"] = usage.get("input_tokens") or metrics["tokens_prompt"]
                        metrics["tokens_completion"] = usage.get("output_tokens") or metrics["tokens_completion"]
                        # Extract text from response.output (API may use content[] or parts[])
                        output = resp.get("output") or []
                        for item in output:
                            if not isinstance(item, dict):
                                continue
                            for c in (item.get("content") or item.get("parts") or []):
                                if isinstance(c, dict) and (c.get("type") == "output_text" or "text" in c):
                                    text = (c.get("text") or "").strip()
                                    if text and text not in content_buffer:
                                        content_buffer += text
                        if not content_buffer.strip():
                            try:
                                log_concentrate_error(
                                    model=model,
                                    error_message="stream_completed_empty",
                                    metrics={"response_keys": list(resp.keys()), "output_len": len(output), "sample": json.dumps(output[:2])[:400] if output else ""},
                                )
                            except Exception:
                                pass
                        break
                    elif event_type in ("error", "response.failed"):
                        metrics["error_occurred"] = True
                        metrics["error_message"] = event.get("message") or str(event.get("response", {}).get("error", ""))
                        try:
                            log_concentrate_error(
                                model=model,
                                error_message=metrics["error_message"],
                            )
                        except Exception:
                            pass
                        yield {"type": "error", "metrics": metrics}
                        return

                end_time = time.time()
                metrics["total_time"] = int((end_time - start_time) * 1000)
                metrics["response_length"] = len(content_buffer)
                metrics["tool_calls"] = tool_calls_buffer
                if metrics["chunk_delays"]:
                    metrics["mean_chunk_delay"] = sum(metrics["chunk_delays"]) / len(metrics["chunk_delays"])
                    metrics["max_chunk_delay"] = max(metrics["chunk_delays"])
                total_tokens = metrics["tokens_prompt"] + metrics["tokens_completion"]
                metrics["estimated_cost"] = (total_tokens / 1000) * 0.01
                yield {"type": "done", "content": content_buffer, "metrics": metrics}

        except httpx.TimeoutException as e:
            metrics["error_occurred"] = True
            metrics["error_type"] = "timeout"
            metrics["error_message"] = str(e)
            try:
                log_concentrate_error(
                    model=model,
                    error_type="timeout",
                    error_message=str(e),
                )
            except Exception:
                pass
            yield {"type": "error", "metrics": metrics}

        except httpx.RequestError as e:
            metrics["error_occurred"] = True
            metrics["error_type"] = "request_error"
            metrics["error_message"] = str(e)
            try:
                log_concentrate_error(
                    model=model,
                    error_type="request_error",
                    error_message=str(e),
                )
            except Exception:
                pass
            yield {"type": "error", "metrics": metrics}

        except Exception as e:
            metrics["error_occurred"] = True
            metrics["error_type"] = "unknown"
            metrics["error_message"] = str(e)
            try:
                log_concentrate_error(
                    model=model,
                    error_type="unknown",
                    error_message=str(e),
                )
            except Exception:
                pass
            yield {"type": "error", "metrics": metrics}

    async def list_models(self) -> List[Dict[str, str]]:
        """
        List available models from Concentrate API.
        """
        try:
            response = await self.client.get(
                f"{self.base_url}/v1/models",
                headers=self.headers,
            )
            response.raise_for_status()
            data = response.json()
            return data.get("data", [])
        except Exception as e:
            print(f"Error listing models: {e}")
            return []


# Global client instance
_client: Optional[ConcentrateClient] = None


def get_client() -> ConcentrateClient:
    """Get or create ConcentrateClient instance."""
    global _client
    if _client is None:
        _client = ConcentrateClient()
    return _client


async def close_client():
    """Close the global client."""
    global _client
    if _client:
        await _client.close()
        _client = None
