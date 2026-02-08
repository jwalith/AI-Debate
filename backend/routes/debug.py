"""
DebugLens API endpoints.
Provides access to monitoring data and analytics.
"""
import json
import httpx
from fastapi import APIRouter, Query, HTTPException
from typing import Optional, Dict, List, Any
from datetime import datetime, timedelta
from pydantic import BaseModel
from config import get_settings
from services.debuglens import get_debuglens
from services.concentrate_client import get_client
from utils.concentrate_feedback_log import log_planning_to_change, get_log_path

router = APIRouter(prefix="/api/debug", tags=["debug"])

# Simple prompt for stream test and raw test
STREAM_TEST_PROMPT = "Reply in one short sentence: What is 2+2?"
RAW_TEST_PROMPT = "What is 2+2?"


@router.get("/metrics")
async def get_metrics(since_hours: int = Query(default=24, ge=1, le=168)) -> Dict:
    """
    Get performance metrics for all models.

    Args:
        since_hours: Look back this many hours (1-168)

    Returns:
        Dictionary of model metrics
    """
    debuglens = await get_debuglens()
    metrics = await debuglens.get_model_metrics(since_hours=since_hours)

    return {
        "period_hours": since_hours,
        "models": metrics,
        "generated_at": datetime.now().isoformat(),
    }


@router.get("/logs")
async def get_logs(
    limit: int = Query(default=100, ge=1, le=1000),
    model: Optional[str] = None,
    errors_only: bool = False
) -> Dict:
    """
    Get recent API request logs.

    Args:
        limit: Maximum number of logs to return
        model: Filter by specific model
        errors_only: Only return error logs

    Returns:
        Dictionary with logs array
    """
    debuglens = await get_debuglens()
    logs = await debuglens.get_recent_logs(
        limit=limit,
        model=model,
        errors_only=errors_only
    )

    return {
        "count": len(logs),
        "limit": limit,
        "filters": {
            "model": model,
            "errors_only": errors_only
        },
        "logs": logs
    }


@router.get("/streaming-health")
async def get_streaming_health(model: Optional[str] = None) -> Dict:
    """
    Get streaming performance analysis.

    Args:
        model: Optional model filter

    Returns:
        Streaming health metrics per model
    """
    debuglens = await get_debuglens()
    health = await debuglens.get_streaming_health(model=model)

    return {
        "models": health,
        "generated_at": datetime.now().isoformat(),
    }


@router.get("/anomalies")
async def detect_anomalies() -> Dict:
    """
    Detect and return recent anomalies in API behavior.

    Returns:
        List of detected anomalies
    """
    debuglens = await get_debuglens()
    anomalies = await debuglens.detect_anomalies()

    return {
        "count": len(anomalies),
        "anomalies": [
            {
                "type": a.anomaly_type,
                "severity": a.severity,
                "description": a.description,
                "timestamp": a.timestamp.isoformat(),
                "affected_requests": a.affected_requests,
                "metadata": a.metadata,
            }
            for a in anomalies
        ],
        "generated_at": datetime.now().isoformat(),
    }


@router.get("/summary")
async def get_summary(since_hours: int = Query(default=24, ge=1, le=168)) -> Dict:
    """
    Get comprehensive summary of API health.

    Args:
        since_hours: Look back this many hours

    Returns:
        Summary statistics
    """
    debuglens = await get_debuglens()

    # Get model metrics
    metrics = await debuglens.get_model_metrics(since_hours=since_hours)

    # Calculate totals
    total_requests = sum(m["total_requests"] for m in metrics.values())
    total_errors = sum(m["failed_requests"] for m in metrics.values())
    total_cost = sum(m["total_cost"] for m in metrics.values())
    total_tool_calls = sum(m["total_tool_calls"] for m in metrics.values())

    # Find best/worst performers
    models_by_latency = sorted(
        metrics.values(),
        key=lambda m: m["avg_latency_ms"]
    )
    fastest_model = models_by_latency[0]["model_name"] if models_by_latency else None
    slowest_model = models_by_latency[-1]["model_name"] if models_by_latency else None

    models_by_reliability = sorted(
        metrics.values(),
        key=lambda m: m["error_rate"]
    )
    most_reliable = models_by_reliability[0]["model_name"] if models_by_reliability else None

    return {
        "period_hours": since_hours,
        "total_requests": total_requests,
        "total_errors": total_errors,
        "total_cost_usd": round(total_cost, 4),
        "total_tool_calls": total_tool_calls,
        "success_rate_percent": round(
            ((total_requests - total_errors) / total_requests * 100)
            if total_requests > 0 else 0,
            2
        ),
        "fastest_model": fastest_model,
        "slowest_model": slowest_model,
        "most_reliable_model": most_reliable,
        "models_tested": len(metrics),
        "generated_at": datetime.now().isoformat(),
    }


@router.get("/cost-breakdown")
async def get_cost_breakdown(since_hours: int = Query(default=24, ge=1, le=168)) -> Dict:
    """
    Get detailed cost breakdown by model.

    Args:
        since_hours: Look back this many hours

    Returns:
        Cost analysis
    """
    debuglens = await get_debuglens()
    metrics = await debuglens.get_model_metrics(since_hours=since_hours)

    cost_by_model = {
        model: {
            "total_cost": m["total_cost"],
            "requests": m["total_requests"],
            "cost_per_request": round(
                m["total_cost"] / m["total_requests"]
                if m["total_requests"] > 0 else 0,
                6
            ),
            "percentage_of_total": 0  # Will calculate below
        }
        for model, m in metrics.items()
    }

    total_cost = sum(m["total_cost"] for m in cost_by_model.values())

    # Calculate percentages
    for model in cost_by_model:
        if total_cost > 0:
            cost_by_model[model]["percentage_of_total"] = round(
                (cost_by_model[model]["total_cost"] / total_cost * 100),
                2
            )

    return {
        "period_hours": since_hours,
        "total_cost_usd": round(total_cost, 4),
        "by_model": cost_by_model,
        "generated_at": datetime.now().isoformat(),
    }


class ConcentrateFeedbackBody(BaseModel):
    """Body for logging a 'planning to change' note re Concentrate API config."""
    planning_to_change: str


@router.post("/concentrate-feedback")
async def post_concentrate_feedback(body: ConcentrateFeedbackBody) -> Dict:
    """
    Log a note like "I used this config, got these errors, and I'm planning to change X."
    Appends to backend/logs/concentrate_api_feedback.log (config + your note).
    """
    log_planning_to_change(body.planning_to_change)
    return {
        "ok": True,
        "message": "Feedback logged. See backend/logs/concentrate_api_feedback.log",
        "log_path": str(get_log_path()),
    }


@router.get("/concentrate-feedback-log")
async def get_concentrate_feedback_log_path() -> Dict:
    """Return path to the Concentrate API feedback log file."""
    return {"log_path": str(get_log_path())}


@router.get("/test-concentrate-stream")
async def test_concentrate_stream(
    model: str = Query("mistral-small", description="Model slug to test"),
    input_format: str = Query("string", description="'string' = plain text only, 'array' = [{role, content}]"),
) -> Dict[str, Any]:
    """
    Run one streaming request to Concentrate and return what we received vs what we parsed.
    Use this to debug why content might be empty. See /test-stream UI page.
    """
    settings = get_settings()
    base_url = settings.concentrate_base_url.rstrip("/")
    api_key = settings.concentrate_api_key
    if not api_key or not api_key.strip():
        raise HTTPException(status_code=500, detail="CONCENTRATE_API_KEY not set")

    url = f"{base_url}/v1/responses"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    # Try both: plain string (docs example) vs array. Some providers return input_tokens:0 for one format.
    if input_format == "array":
        input_payload = [{"role": "user", "content": STREAM_TEST_PROMPT}]
    else:
        input_payload = STREAM_TEST_PROMPT  # plain string, no "user:" prefix
    payload = {
        "model": model,
        "input": input_payload,
        "stream": True,
        "temperature": 0.3,
    }

    event_types_seen: List[str] = []
    events_record: List[Dict[str, Any]] = []
    completed_output_sample: Optional[str] = None
    content_from_raw = ""

    async with httpx.AsyncClient(timeout=45.0) as client:
        async with client.stream("POST", url, headers=headers, json=payload) as response:
            if response.status_code != 200:
                body = (await response.aread()).decode(errors="replace")
                return {
                    "ok": False,
                    "model": model,
                    "http_status": response.status_code,
                    "error": body[:500],
                    "event_types_seen": [],
                    "events": [],
                    "content_extracted": "",
                    "content_length": 0,
                }
            async for line in response.aiter_lines():
                if not line or not line.strip() or not line.startswith("data: "):
                    continue
                data_str = line[6:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    event = json.loads(data_str)
                except json.JSONDecodeError:
                    continue
                ev_type = event.get("type", "")
                if ev_type and ev_type not in event_types_seen:
                    event_types_seen.append(ev_type)
                # Record a safe sample (keys + small payload)
                ev_keys = list(event.keys()) if isinstance(event, dict) else []
                sample = json.dumps(event)[:600] if isinstance(event, dict) else str(event)[:600]
                events_record.append({"type": ev_type, "keys": ev_keys, "sample": sample})

                # Parse like the real client to see what we'd extract
                if ev_type == "response.output_text.delta":
                    content_from_raw += event.get("delta") or ""
                elif ev_type == "response.output_text.done":
                    content_from_raw += event.get("text") or ""
                elif ev_type == "response.output_item.done":
                    item = event.get("item") or {}
                    for c in (item.get("content") or []):
                        if isinstance(c, dict) and c.get("type") == "output_text":
                            content_from_raw += (c.get("text") or "").strip()
                elif ev_type == "response.content_part.done":
                    part = event.get("part") or {}
                    if isinstance(part, dict) and part.get("type") == "output_text":
                        content_from_raw += (part.get("text") or "").strip()
                elif ev_type == "response.in_progress":
                    resp = event.get("response") or {}
                    for item in resp.get("output") or []:
                        if not isinstance(item, dict):
                            continue
                        for c in (item.get("content") or item.get("parts") or []):
                            if isinstance(c, dict) and (c.get("type") == "output_text" or "text" in c):
                                t = (c.get("text") or "").strip()
                                if t and t not in content_from_raw:
                                    content_from_raw += t
                elif ev_type == "response.completed":
                    resp = event.get("response") or {}
                    output = resp.get("output") or []
                    for item in output:
                        if not isinstance(item, dict):
                            continue
                        for c in (item.get("content") or item.get("parts") or []):
                            if isinstance(c, dict) and (c.get("type") == "output_text" or "text" in c):
                                t = (c.get("text") or "").strip()
                                if t and t not in content_from_raw:
                                    content_from_raw += t
                    completed_output_sample = json.dumps(output, indent=2)[:2000] if output else "[]"

    return {
        "ok": True,
        "model": model,
        "prompt": STREAM_TEST_PROMPT,
        "request_sent": {
            "input": input_payload,
            "model": model,
            "stream": True,
            "temperature": 0.3,
        },
        "event_types_seen": event_types_seen,
        "events_count": len(events_record),
        "events": events_record[-15:],
        "content_extracted_raw_parse": content_from_raw,
        "content_extracted_client": content_from_raw,
        "content_length_raw": len(content_from_raw),
        "content_length_client": len(content_from_raw),
        "completed_output_sample": completed_output_sample,
    }


@router.get("/concentrate-raw")
async def concentrate_raw(
    model: str = Query("mistral-small", description="Model slug"),
) -> Dict[str, Any]:
    """
    Minimal send/receive: one NON-STREAMING POST to Concentrate.
    Returns exactly what we sent and the full response body.
    Use /raw-test page to see request + response with no streaming/parsing.
    """
    settings = get_settings()
    base_url = settings.concentrate_base_url.rstrip("/")
    api_key = settings.concentrate_api_key
    if not api_key or not api_key.strip():
        raise HTTPException(status_code=500, detail="CONCENTRATE_API_KEY not set")

    url = f"{base_url}/v1/responses"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = {
        "model": model,
        "input": RAW_TEST_PROMPT,
        "stream": False,
        "temperature": 0.3,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.post(url, headers=headers, json=body)
            raw = resp.content
            try:
                response_body = json.loads(raw.decode())
            except Exception:
                response_body = {"_raw": raw.decode(errors="replace")[:2000]}
            return {
                "request_sent": body,
                "response_status": resp.status_code,
                "response_headers": dict(resp.headers),
                "response_body": response_body,
            }
        except Exception as e:
            return {
                "request_sent": body,
                "response_status": None,
                "error": str(e),
                "response_body": None,
            }
