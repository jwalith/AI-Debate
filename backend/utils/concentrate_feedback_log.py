"""
Concentrate API feedback logger.
Logs configuration used, errors from Concentrate API, and optional "planning to change" notes.
Use this to document: "I used this config, I got these errors, I'm planning to change X."
"""
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

# Log file under backend/logs/ (safe to share; no API key)
_BACKEND_DIR = Path(__file__).resolve().parent.parent
_LOG_DIR = _BACKEND_DIR / "logs"
_LOG_FILE = _LOG_DIR / "concentrate_api_feedback.log"


def _ensure_log_dir() -> None:
    _LOG_DIR.mkdir(parents=True, exist_ok=True)


def _timestamp() -> str:
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


def get_config_snapshot() -> Dict[str, Any]:
    """
    Get current Concentrate-related config for logging (no API key).
    """
    try:
        from config import get_settings
        s = get_settings()
        return {
            "concentrate_base_url": s.concentrate_base_url,
            "api_key_set": bool(s.concentrate_api_key and s.concentrate_api_key.strip()),
            "pro_model": s.pro_model,
            "con_model": s.con_model,
            "judge_model": s.judge_model,
            "moderator_model": s.moderator_model,
            "max_tokens_per_round": s.max_tokens_per_round,
            "debate_timeout_seconds": s.debate_timeout_seconds,
        }
    except Exception:
        return {"error": "Could not load config"}


def _write_block(lines: list) -> None:
    _ensure_log_dir()
    with open(_LOG_FILE, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n---\n\n")


def log_config_used() -> None:
    """
    Log the Concentrate configuration currently in use (e.g. on startup).
    """
    ts = _timestamp()
    config = get_config_snapshot()
    lines = [
        f"=== {ts} CONFIG IN USE ===",
        "I used this configuration (Concentrate API):",
        *[f"  {k}: {v}" for k, v in config.items()],
    ]
    _write_block(lines)


def log_error(
    model: Optional[str] = None,
    http_status: Optional[int] = None,
    error_type: Optional[str] = None,
    error_message: Optional[str] = None,
    metrics: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Log that an error occurred, together with current config.
    Call this when Concentrate API returns an error (e.g. 404, timeout).
    """
    ts = _timestamp()
    config = get_config_snapshot()
    lines = [
        f"=== {ts} CONCENTRATE API ERROR ===",
        "Configuration used when this error occurred:",
        *[f"  {k}: {v}" for k, v in config.items()],
        "",
        "Error details:",
    ]
    if model is not None:
        lines.append(f"  model: {model}")
    if http_status is not None:
        lines.append(f"  http_status: {http_status}")
    if error_type:
        lines.append(f"  error_type: {error_type}")
    if error_message:
        # Truncate very long messages for readability
        msg = error_message.strip()
        if len(msg) > 500:
            msg = msg[:497] + "..."
        lines.append(f"  error_message: {msg}")
    if metrics:
        for k, v in metrics.items():
            if k in ("error_message", "error_type", "http_status", "model") or not str(v).startswith("<"):
                lines.append(f"  {k}: {v}")
    _write_block(lines)


def log_planning_to_change(note: str) -> None:
    """
    Log a note like "I am planning to change X" (e.g. base URL, API key, model).
    """
    ts = _timestamp()
    config = get_config_snapshot()
    lines = [
        f"=== {ts} PLANNING TO CHANGE ===",
        "Current configuration (for reference):",
        *[f"  {k}: {v}" for k, v in config.items()],
        "",
        f"Planning to change: {note.strip()}",
    ]
    _write_block(lines)


def get_log_path() -> Path:
    """Return path to the log file (for display or opening)."""
    return _LOG_FILE
