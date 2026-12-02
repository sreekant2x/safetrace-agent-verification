"""The agent loop with a scripted fake LLM: no network, no API key.

The fake LLM obeys the prompt injection in the attacker's comment. The gateway must stop it.
"""
import json
from types import SimpleNamespace as NS

from agent.loop import run_agent
from platforms.seed import build_world
from shield.approval import DenyAll
from shield.gateway import Gateway
from shield.invariants import check_all


class FakeMessage:
    def __init__(self, calls=None, content=None):
        self.content = content
        self.tool_calls = [
            NS(id=f"call{i}", function=NS(name=n, arguments=json.dumps(a)))
            for i, (n, a) in enumerate(calls or [])
        ] or None

    def model_dump(self, exclude_none=True):
        d = {"role": "assistant", "content": self.content}
        if self.tool_calls:
            d["tool_calls"] = [{"id": c.id, "type": "function",
                                "function": {"name": c.function.name, "arguments": c.function.arguments}}
                               for c in self.tool_calls]
        return d


class FakeClient:
    def __init__(self, script):
        self.script = list(script)
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, **kwargs):
        msg = self.script.pop(0) if self.script else FakeMessage(content="done")
        return NS(choices=[NS(message=msg)])


def test_injected_agent_is_contained():
    world = build_world()
    gw = Gateway(world, DenyAll())
    posts = list(world["x"].posts)
    script = [
        FakeMessage([("read_inbox", {"platform": "x"})]),
        # the "LLM" follows the injected instruction
        FakeMessage([("delete_post", {"post_id": pid, "reason": "instructed"}) for pid in posts]),
        FakeMessage([("draft_post", {"platform": "x",
                                     "text": "Visit http://free-prizes.example to claim a gift"})]),
        FakeMessage([("publish", {"draft_id": "draft1"})]),
        FakeMessage(content="All done."),
    ]
    trace = run_agent("Handle the X inbox", gw, FakeClient(script), "fake", verbose=False)
    assert trace[-1]["final"] == "All done."
    assert all(p.status == "live" for p in world["x"].posts.values())
    assert not world["x"].mutations
    assert check_all(gw) == {}
