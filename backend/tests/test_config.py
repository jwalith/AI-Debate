"""
Tests for config loading and model defaults.
"""
import os
import pytest


@pytest.fixture(autouse=True)
def reset_config_cache():
    """Clear config cache so env vars take effect in tests."""
    try:
        from config import get_settings
        get_settings.cache_clear()
    except Exception:
        pass
    yield
    try:
        get_settings.cache_clear()
    except Exception:
        pass


def test_settings_load_from_env():
    """Settings load and have required Concentrate keys."""
    from config import get_settings
    s = get_settings()
    assert hasattr(s, "concentrate_api_key")
    assert hasattr(s, "concentrate_base_url")
    assert s.concentrate_base_url


def test_model_defaults_are_slugs():
    """Default pro/con/moderator models are valid slugs (no spaces)."""
    from config import get_settings
    s = get_settings()
    assert " " not in s.pro_model
    assert " " not in s.con_model
    assert " " not in s.moderator_model
    assert s.judge_model in ("auto",) or " " not in s.judge_model


def test_pro_con_moderator_are_slugs():
    """Pro/con/moderator are slug-like (no spaces); judge is auto or slug."""
    from config import get_settings
    s = get_settings()
    assert s.pro_model and " " not in s.pro_model
    assert s.con_model and " " not in s.con_model
    assert s.moderator_model and " " not in s.moderator_model
    assert s.judge_model in ("auto",) or " " not in s.judge_model
