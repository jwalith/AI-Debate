"""
Test script: verify Concentrate API responds to the PRO/CON models in use.
Run from the backend directory:  python test_concentrate_models.py

Uses the same .env as the app (CONCENTRATE_API_KEY, CONCENTRATE_BASE_URL).
Tests: llama-3.1-8b-instruct (PRO), mistral-small (CON).
"""
import json
import sys
from pathlib import Path

# Ensure backend root is on path
_backend = Path(__file__).resolve().parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))

import httpx
from config import get_settings


# Models to test (slugs sent to Concentrate)
MODELS_TO_TEST = [
    ("llama-3.1-8b-instruct", "Llama 3.1 8B Instruct (PRO)"),
    ("mistral-small", "Mistral Small (CON)"),
]

# Simple prompt used for the test
TEST_PROMPT = "Reply with exactly one short sentence: What is 2+2?"


def test_model_stream(slug: str, base_url: str, api_key: str, timeout: float = 45.0, debug: bool = False) -> dict:
    """Send one streaming request and collect text from SSE (same flow as app)."""
    url = f"{base_url.rstrip('/')}/v1/responses"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": slug,
        "input": TEST_PROMPT,
        "stream": True,
        "temperature": 0.3,
    }
    content_buffer = ""
    event_types_seen = []
    with httpx.Client(timeout=timeout) as client:
        with client.stream("POST", url, headers=headers, json=payload) as response:
            if response.status_code != 200:
                body = response.read().decode(errors="replace")
                return {"slug": slug, "status_code": response.status_code, "ok": False, "data": {"message": body}}
            for line in response.iter_lines():
                if not line or not line.strip() or not line.startswith("data: "):
                    continue
                data_str = line[6:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    event = json.loads(data_str)
                except json.JSONDecodeError:
                    continue
                event_type = event.get("type", "")
                if event_type and event_type not in event_types_seen:
                    event_types_seen.append(event_type)
                if event_type == "response.output_text.delta":
                    content_buffer += event.get("delta") or ""
                elif event_type == "response.output_text.done":
                    content_buffer += event.get("text") or ""
                elif event_type == "response.output_item.done":
                    item = event.get("item") or {}
                    for c in (item.get("content") or []):
                        if isinstance(c, dict) and c.get("type") == "output_text":
                            content_buffer += (c.get("text") or "")
                elif event_type == "response.completed":
                    resp = event.get("response") or {}
                    output = resp.get("output") or []
                    for item in output:
                        if isinstance(item, dict):
                            for c in (item.get("content") or []):
                                if isinstance(c, dict) and c.get("type") == "output_text":
                                    content_buffer += (c.get("text") or "")
                    break
                elif event_type in ("error", "response.failed"):
                    return {
                        "slug": slug,
                        "status_code": 200,
                        "ok": False,
                        "data": {"message": event.get("message") or str(event)},
                        "content": content_buffer,
                    }
    out = {
        "slug": slug,
        "status_code": 200,
        "ok": True,
        "data": {},
        "content": content_buffer,
    }
    if debug and event_types_seen:
        out["event_types_seen"] = event_types_seen
    return out


def test_model(slug: str, base_url: str, api_key: str, timeout: float = 45.0) -> dict:
    """Send one non-streaming request to Concentrate for the given model slug."""
    url = f"{base_url.rstrip('/')}/v1/responses"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": slug,
        "input": TEST_PROMPT,
        "stream": False,
        "temperature": 0.3,
    }
    with httpx.Client(timeout=timeout) as client:
        response = client.post(url, headers=headers, json=payload)
        body = response.content
        try:
            data = response.json()
        except Exception:
            data = {"_raw": body.decode(errors="replace")[:500]}
    return {
        "slug": slug,
        "status_code": response.status_code,
        "data": data,
        "ok": response.status_code == 200,
    }


def main():
    try:
        settings = get_settings()
    except Exception as e:
        print("Failed to load config (.env):", e)
        return 1

    base_url = settings.concentrate_base_url
    api_key = settings.concentrate_api_key
    if not api_key or not api_key.strip():
        print("CONCENTRATE_API_KEY is missing or empty in .env")
        return 1

    print("Concentrate API model test (non-streaming + streaming)")
    print("Base URL:", base_url)
    print("Prompt:", TEST_PROMPT)
    print("-" * 60)

    all_ok = True
    for slug, label in MODELS_TO_TEST:
        print(f"\n[Non-streaming] {label} (slug: {slug})")
        result = test_model(slug, base_url, api_key)
        status = result["status_code"]
        data = result["data"]

        if result["ok"]:
            output = data.get("output") or []
            text = ""
            for item in output:
                if isinstance(item, dict):
                    content = item.get("content") or []
                    for c in content:
                        if isinstance(c, dict) and c.get("type") == "output_text":
                            text = (c.get("text") or "").strip()
                            break
                if text:
                    break
            if not text:
                text = json.dumps(data)[:300]
            print(f"  Status: {status} OK")
            print(f"  Response: {text[:200]}{'...' if len(text) > 200 else ''}")
        else:
            all_ok = False
            err_msg = data.get("message") or data.get("error") or json.dumps(data)[:200]
            print(f"  Status: {status} FAIL")
            print(f"  Error: {err_msg}")

        print(f"\n[Streaming] {label} (slug: {slug})")
        stream_result = test_model_stream(slug, base_url, api_key, debug=True)
        if stream_result["ok"]:
            content = (stream_result.get("content") or "").strip()
            print(f"  Status: 200 OK")
            print(f"  Response: {(content[:200] + '...') if len(content) > 200 else content or '(empty)'}")
            if not content and stream_result.get("event_types_seen"):
                print(f"  (Event types seen: {stream_result['event_types_seen']})")
        else:
            all_ok = False
            print(f"  Status: FAIL")
            print(f"  Error: {stream_result.get('data', {}).get('message', stream_result)}")

    print("\n" + "-" * 60)
    print("Result: All models OK" if all_ok else "Result: One or more models failed")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
