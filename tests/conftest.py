import os
import tempfile
from pathlib import Path

# Isolated storage + fake secret BEFORE the app is imported.
_tmp = tempfile.mkdtemp(prefix="hld-test-")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_tmp}/test.db"
os.environ["DOCUMENTS_DIR"] = str(Path(_tmp) / "docs")
os.environ["M365_DIRECT_LINE_SECRET"] = "test-secret"
os.environ["API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.m365_agent import get_agent_client


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:  # runs lifespan (creates tables, builds index)
        yield c


@pytest.fixture
def fake_agent(monkeypatch):
    """Replace the network call to Copilot Studio; records the prompt it receives."""
    agent = get_agent_client()
    calls = []

    async def fake_ask(question, conversation_id=None, user_id="user", **kw):
        calls.append(question)
        return "Per Payment_HLD_v1.0.md the order is retried.", "conv-1", 123

    monkeypatch.setattr(agent, "ask", fake_ask)
    return calls
