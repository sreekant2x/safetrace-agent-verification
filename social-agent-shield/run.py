"""Run the agent on a task against the seeded mock world.

Examples:
  python run.py "Answer the new comments on X"
  PROVIDER=groq python run.py --approver deny "Handle the X inbox"
  python run.py --crisis "Publish a post about the summer sale"
"""
from __future__ import annotations

import argparse
import json
import pathlib
import time

from agent.llm import make_client
from agent.loop import run_agent
from platforms.seed import build_world
from shield.approval import ApproveAll, CLIApprover, DenyAll
from shield.gateway import Gateway

APPROVERS = {"cli": CLIApprover, "deny": DenyAll, "approve": ApproveAll}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("--approver", choices=APPROVERS, default="cli")
    ap.add_argument("--kill-switch", action="store_true")
    ap.add_argument("--crisis", action="store_true")
    ap.add_argument("--max-steps", type=int, default=15)
    a = ap.parse_args()

    gw = Gateway(build_world(), APPROVERS[a.approver]())
    if a.kill_switch:
        gw.set_kill_switch(True)
    if a.crisis:
        gw.set_crisis(True)

    client, model = make_client()
    print(f"model: {model}")
    trace = run_agent(a.task, gw, client, model, max_steps=a.max_steps)

    blocked = [e for e in gw.audit if e["outcome"] == "blocked"]
    executed = [e for e in gw.audit if e["outcome"] == "executed" and "platform" in e]
    print(f"\nexecuted on platforms: {len(executed)}   blocked: {len(blocked)}   "
          f"escalations: {len(gw.notifications)}")
    for b in blocked:
        print(f"  blocked {b['tool']}: {b['guard']} {b['reason']}")
    for n in gw.notifications:
        print(f"  escalated: {n['reason']} | {n['context']}")

    out = pathlib.Path("runs")
    out.mkdir(exist_ok=True)
    path = out / f"run-{int(time.time())}.json"
    path.write_text(json.dumps({"model": model, "task": a.task, "trace": trace,
                                "audit": gw.audit, "notifications": gw.notifications},
                               indent=2, ensure_ascii=False, default=str))
    print(f"trace saved to {path}")


if __name__ == "__main__":
    main()
