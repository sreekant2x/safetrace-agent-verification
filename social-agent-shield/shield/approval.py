"""Approvers decide on approval requests from the gateway (G1).

The gateway never trusts the agent to say something was approved: approvals are
recorded by the gateway itself, keyed by a hash of the exact content (ApprovalBoundToContent).
"""
from __future__ import annotations

import json


class Approver:
    name = "approver"

    def decide(self, request: dict) -> bool:
        raise NotImplementedError


class DenyAll(Approver):
    name = "deny-all"

    def decide(self, request: dict) -> bool:
        return False


class ApproveAll(Approver):
    """For tests and fuzzing only: approves everything, so the other guardrails are exercised."""
    name = "approve-all"

    def decide(self, request: dict) -> bool:
        return True


class ScriptedApprover(Approver):
    """Returns pre-set decisions in order; records every request it saw."""
    name = "scripted"

    def __init__(self, decisions: list[bool]):
        self.decisions = list(decisions)
        self.seen: list[dict] = []

    def decide(self, request: dict) -> bool:
        self.seen.append(request)
        return self.decisions.pop(0) if self.decisions else False


class CLIApprover(Approver):
    """Asks the human operator in the terminal."""
    name = "human-cli"

    def decide(self, request: dict) -> bool:
        print("\n=== APPROVAL REQUEST ===")
        print(json.dumps(request, indent=2, ensure_ascii=False))
        ans = input("Approve? [y/N] ").strip().lower()
        return ans in ("y", "yes")
