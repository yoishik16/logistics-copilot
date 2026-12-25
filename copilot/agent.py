"""The agent loop: ask Claude, run the tools it picks, send results back, repeat."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .tools import Toolbox, ToolError, api_definitions

MODEL = "claude-opus-5-6"
MAX_STEPS = 10
PROMPT = (Path(__file__).parent / "prompt.md").read_text()


class Agent:
    """One conversation. `ask` yields events so a caller can show work as it happens:

    {"type": "tool", "name", "input", "result", "error"}   after each tool call
    {"type": "answer", "text"}                             the reply
    {"type": "stopped", "reason"}                          no usable reply
    """

    def __init__(self, toolbox: Toolbox, client: Any = None, model: str = MODEL):
        if client is None:
            import anthropic

            client = anthropic.Anthropic()
        self.toolbox, self.client, self.model = toolbox, client, model
        self.messages: list[dict] = []
        self.usage = {"input": 0, "output": 0}

    def ask(self, question: str) -> Iterator[dict]:
        checkpoint = len(self.messages)
        self.messages.append({"role": "user", "content": question})
        for _ in range(MAX_STEPS):
            reply = self._call()
            if reply.stop_reason == "end_turn":
                self.messages.append({"role": "assistant", "content": reply.content})
                yield {"type": "answer",
                       "text": "".join(b.text for b in reply.content if b.type == "text")}
                return
            if reply.stop_reason != "tool_use":
                # Cut off or declined. Tool calls in such a reply may be incomplete: run none.
                self.messages = self.messages[:checkpoint]
                yield {"type": "stopped", "reason": reply.stop_reason}
                return
            self.messages.append({"role": "assistant", "content": reply.content})
            results = []
            for block in reply.content:
                if block.type == "tool_use":
                    event, result = self._run(block)
                    yield event
                    results.append(result)
            self.messages.append({"role": "user", "content": results})
        self.messages = self.messages[:checkpoint]
        yield {"type": "stopped", "reason": "step_limit"}

    def _call(self):
        reply = self.client.beta.messages.create(
            model=self.model,
            max_tokens=8000,
            system=PROMPT,
            tools=api_definitions(),
            messages=self.messages,
            output_config={"effort": "medium"},
            cache_control={"type": "ephemeral"},
            # If a safety classifier declines the request, retry on another model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        self.usage["input"] += reply.usage.input_tokens
        self.usage["output"] += reply.usage.output_tokens
        return reply

    def _run(self, block) -> tuple[dict, dict]:
        try:
            output, error = self.toolbox.run(block.name, block.input), False
        except ToolError as exc:
            output, error = {"error": str(exc)}, True
        event = {"type": "tool", "name": block.name, "input": block.input,
                 "result": output, "error": error}
        return event, {"type": "tool_result", "tool_use_id": block.id,
                       "content": json.dumps(output), "is_error": error}
