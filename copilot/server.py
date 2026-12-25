"""Local web server: serves the demo page and runs the agent with your own API key.

It binds to localhost, keeps conversations in memory and has no login. Put real
authentication in front of it before exposing it to anyone else.
"""

from __future__ import annotations

import json
import threading
from collections import OrderedDict
from pathlib import Path

import anthropic
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .agent import MODEL, Agent
from .database import build
from .tools import Toolbox

WEB = Path(__file__).resolve().parent.parent / "web"
MAX_CONVERSATIONS = 50

app = FastAPI(title="Logistics operations copilot")
_agents: OrderedDict[str, tuple[Agent, threading.Lock]] = OrderedDict()
_registry = threading.Lock()


class Question(BaseModel):
    conversation: str = Field(min_length=8, max_length=64)
    text: str = Field(min_length=1, max_length=2000)


def agent_for(conversation: str) -> tuple[Agent, threading.Lock]:
    with _registry:
        if conversation not in _agents:
            _agents[conversation] = (Agent(Toolbox(build())), threading.Lock())
            if len(_agents) > MAX_CONVERSATIONS:
                _agents.popitem(last=False)
        _agents.move_to_end(conversation)
        return _agents[conversation]


@app.get("/api/health")
def health() -> dict:
    return {"model": MODEL}


@app.post("/api/ask")
def ask(q: Question) -> StreamingResponse:
    def events():
        try:
            agent, lock = agent_for(q.conversation)
            with lock:
                for event in agent.ask(q.text):
                    yield json.dumps(event) + "\n"
        except anthropic.AuthenticationError:
            yield json.dumps({"type": "stopped", "reason": "API key missing or rejected"}) + "\n"
        except anthropic.RateLimitError:
            yield json.dumps({"type": "stopped", "reason": "rate limited, try again shortly"}) + "\n"
        except anthropic.APIStatusError as exc:
            yield json.dumps({"type": "stopped", "reason": f"API error {exc.status_code}"}) + "\n"
        except anthropic.AnthropicError as exc:
            yield json.dumps({"type": "stopped", "reason": type(exc).__name__}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
