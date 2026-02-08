"""
Pytest configuration and shared fixtures.
Run tests from backend directory: pytest tests/ -v
Skip live API tests: pytest tests/ -v -m "not live"
"""
import os
import sys
from pathlib import Path

import pytest

# Backend root on path so imports like config, services work
BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

# Ensure .env is loaded when running tests (conftest loads first)
os.chdir(BACKEND)


def pytest_configure(config):
    config.addinivalue_line("markers", "live: mark test as requiring live Concentrate API (network + API key)")


