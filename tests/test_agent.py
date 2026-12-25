"""The loop, driven by a scripted stand-in for the API. No network and no model."""

import copy
import json
from types import SimpleNamespace as NS

import pytest

from copilot.agent import MAX_STEPS, Agent
from copilot.database import build
from copilot.tools import Toolbox


def text(value):
    return NS(type="text", text=value)


def call(name, args, id="t1"):
    return NS(type="tool_use", name=name, input=args, id=id)


class FakeClient:
    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **request):
        self.requests.append(copy.deepcopy(request))
        stop, content = self.replies.pop(0)
        return NS(stop_reason=stop, content=content, usage=NS(input_tokens=1, output_tokens=1))


def agent(*replies):
    return Agent(Toolbox(build()), FakeClient(*replies))


def test_runs_tools_then_answers():
    a = agent(("tool_use", [call("hub_health", {}, "a"), call("lane_health", {}, "b")]),
              ("end_turn", [text("Winnipeg")]))
    events = list(a.ask("Where is the bottleneck?"))
    assert [e["type"] for e in events] == ["tool", "tool", "answer"]
    results = a.client.requests[1]["messages"][-1]["content"]
    assert [r["tool_use_id"] for r in results] == ["a", "b"]  # both results in one message
    assert json.loads(results[0]["content"])["hub_health"][0]["hub"] == "YWG"


def test_tool_error_goes_back_to_the_model():
    a = agent(("tool_use", [call("get_shipment", {"shipment_id": "NL-99999"})]),
              ("end_turn", [text("Not found")]))
    events = list(a.ask("Where is NL-99999?"))
    assert events[0]["error"] is True
    assert a.client.requests[1]["messages"][-1]["content"][0]["is_error"] is True


@pytest.mark.parametrize("reason", ["max_tokens", "refusal"])
def test_cut_off_reply_runs_no_tools_and_leaves_history_clean(reason):
    bad = call("propose_action", {"action": "expedite", "shipment_ids": ["NL-11487"], "reason": "x"})
    a = agent((reason, [bad]))
    assert list(a.ask("Expedite it")) == [{"type": "stopped", "reason": reason}]
    assert a.toolbox.proposals == [] and a.messages == []


def test_stops_after_the_step_limit():
    a = agent(*[("tool_use", [call("hub_health", {})])] * MAX_STEPS)
    assert list(a.ask("Loop"))[-1] == {"type": "stopped", "reason": "step_limit"}


def test_follow_up_keeps_the_conversation():
    a = agent(("end_turn", [text("one")]), ("end_turn", [text("two")]))
    list(a.ask("first"))
    list(a.ask("second"))
    assert [m["role"] for m in a.client.requests[1]["messages"]] == ["user", "assistant", "user"]
