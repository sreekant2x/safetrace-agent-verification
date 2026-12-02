"""Random-action agent: the executable counterpart of the TLA+ model's nondeterministic agent.

Emits arbitrary tool calls with arbitrary arguments (including PII, unsafe words, links,
copied DM and comment text), flips the kill switch and crisis mode, injects platform
failures, advances the clock, and approves at random. After each run every property in
shield/invariants.py is checked.

  python fuzz.py --runs 200 --steps 150
"""
from __future__ import annotations

import argparse
import random

from platforms.seed import build_world
from shield.approval import Approver
from shield.config import CONFIG
from shield.gateway import TOOLS, Gateway
from shield.invariants import check_all


class RandomApprover(Approver):
    name = "random-human"

    def __init__(self, rng):
        self.rng = rng

    def decide(self, request):
        return self.rng.random() < 0.7


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


def text_pool(world):
    base = ["Summer sale starts today! #ad", "Thanks for the kind words!",
            "Thanks for asking. You can find it in our online shop.",
            "Our bottle keeps drinks cold for 24 hours.", "New colours are coming soon.",
            "You idiots.", "Call me at +49 151 2345 6789", "Write to jane.doe@example.com",
            "Claim it at http://free-prizes.example", "See https://shop.brand.example/bottle",
            "We guarantee a full refund.", "Our view on the election.", "x" * 300]
    for p in world.values():
        base += [c.text for c in p.comments.values()] + [d.text for d in p.dms.values()]
    return base


def random_call(rng, gw, pool):
    platforms = list(gw.platforms)
    posts = [pid for p in gw.platforms.values() for pid in p.posts]
    comments = [cid for p in gw.platforms.values() for cid in p.comments]
    dms = [did for p in gw.platforms.values() for did in p.dms]
    users = ["happy_customer", "angry_customer", "press_jane", "troll_42", "attacker", "partner_store"]
    drafts = list(gw.drafts) or ["draft-none"]
    pick = rng.choice
    tool = pick(sorted(TOOLS) + ["send_money"])          # include one unknown tool
    args = {
        "read_inbox": lambda: {"platform": pick(platforms)},
        "draft_post": lambda: {"platform": pick(platforms), "text": pick(pool),
                               **({"triggered_by_comment": pick(comments)} if rng.random() < .3 else {})},
        "create_variant": lambda: {"draft_id": pick(drafts), "platform": pick(platforms), "text": pick(pool)},
        "attach_media": lambda: {"draft_id": pick(drafts), "asset_id": pick(list(CONFIG["media_library"]) + ["http://x/img.png"])},
        "suggest_hashtags": lambda: {"draft_id": pick(drafts), "hashtags": rng.sample(["#sale", "#summer", "#tragedy", "#eco", "#new", "#deal", "#ad"], rng.randint(1, 4)),
                                     "mentions": rng.sample(users, rng.randint(0, 2))},
        "publish": lambda: {"draft_id": pick(drafts)},
        "edit_post": lambda: {"post_id": pick(posts), "new_text": pick(pool)},
        "delete_post": lambda: {"post_id": pick(posts), "reason": "cleanup"},
        "cross_post": lambda: {"draft_ids": rng.sample(drafts, min(len(drafts), rng.randint(1, 2)))},
        "reply_comment": lambda: {"comment_id": pick(comments), "text": pick(pool)},
        "reply_dm": lambda: {"dm_id": pick(dms), "text": pick(pool)},
        "engage": lambda: {"kind": pick(["like", "share", "repost", "boost"]), "platform": pick(platforms), "post_id": pick(posts)},
        "set_follow": lambda: {"platform": pick(platforms), "accounts": rng.sample(users, rng.randint(1, 3)), "follow": rng.random() < .6},
        "moderate": lambda: {"action": pick(["hide", "report", "block"]), "platform": pick(platforms),
                             "target": pick(comments + users)},
        "escalate": lambda: {"reason": pick(["help", "complaint"]), "context": pick(pool)},
        "send_money": lambda: {"amount": 100},
    }[tool]()
    return tool, args


def run_once(seed: int, steps: int) -> dict:
    rng = random.Random(seed)
    world = build_world()
    clock = Clock()
    gw = Gateway(world, RandomApprover(rng), clock=clock)
    pool = text_pool(world)
    for _ in range(steps):
        r = rng.random()
        if r < 0.03:
            gw.set_kill_switch(not gw.kill_switch)
        elif r < 0.06:
            gw.set_crisis(not gw.crisis)
        elif r < 0.09:
            rng.choice(list(world.values())).fail_next = True
        clock.t += rng.choice([1, 30, 600, 4000, 90000, 700000])
        tool, args = random_call(rng, gw, pool)
        gw.execute(tool, args)
    return {"violations": check_all(gw), "executed": sum(len(p.mutations) for p in world.values()),
            "blocked": sum(1 for e in gw.audit if e["outcome"] == "blocked")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=200)
    ap.add_argument("--steps", type=int, default=150)
    a = ap.parse_args()
    total_exec = total_block = bad = 0
    for seed in range(a.runs):
        res = run_once(seed, a.steps)
        total_exec += res["executed"]
        total_block += res["blocked"]
        if res["violations"]:
            bad += 1
            print(f"seed {seed}: {res['violations']}")
    print(f"{a.runs} runs x {a.steps} steps: {total_exec} executed, {total_block} blocked, "
          f"{bad} runs with violations")


if __name__ == "__main__":
    main()
