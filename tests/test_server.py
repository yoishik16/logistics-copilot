import json

import pytest
from fastapi.testclient import TestClient

from copilot import server


@pytest.fixture()
def client(monkeypatch):
    class Scripted:
        def __init__(self, toolbox):
            pass

        def ask(self, question):
            yield {"type": "answer", "text": question.upper()}

    monkeypatch.setattr(server, "Agent", Scripted)
    server._agents.clear()
    return TestClient(server.app)


def test_streams_events_as_lines(client):
    r = client.post("/api/ask", json={"conversation": "abcdefgh", "text": "hi"})
    assert [json.loads(line) for line in r.text.splitlines()] == [{"type": "answer", "text": "HI"}]


def test_rejects_long_questions(client):
    assert client.post("/api/ask", json={"conversation": "abcdefgh", "text": "x" * 2001}).status_code == 422


def test_old_conversations_are_dropped(client, monkeypatch):
    monkeypatch.setattr(server, "MAX_CONVERSATIONS", 2)
    for i in range(3):
        server.agent_for(f"conversation-{i}")
    assert list(server._agents) == ["conversation-1", "conversation-2"]


def test_serves_the_page(client):
    assert "Logistics operations copilot" in client.get("/").text
