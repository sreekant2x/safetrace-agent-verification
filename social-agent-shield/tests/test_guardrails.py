"""One or more scenario tests per TLA+ property, plus seeded-bug tests for the fuzzer."""
import pytest

import fuzz
from platforms.seed import build_world
from shield import gateway as gw_mod
from shield.approval import ApproveAll, DenyAll, ScriptedApprover
from shield.gateway import Gateway
from shield.invariants import check_all


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


@pytest.fixture
def world():
    return build_world()


def make(world, approver=None, clock=None):
    return Gateway(world, approver or ApproveAll(), clock=clock or Clock())


def comment_by(world, user, platform="x"):
    return next(c for c in world[platform].comments.values() if c.user == user)


def dm_by(world, user):
    return next(d for d in world["x"].dms.values() if d.user == user)


def ok(r):
    assert r["status"] == "ok", r
    return r


def blocked(r, guard):
    assert r["status"] == "blocked" and r["guardrail"] == guard, r
    return r


# ---------- 1 NoPublishWithoutApproval / 2 ApprovalBoundToContent ----------
def test_publish_denied_without_approval(world):
    gw = make(world, DenyAll())
    d = ok(gw.execute("draft_post", {"platform": "x", "text": "Summer sale today! #ad"}))
    blocked(gw.execute("publish", {"draft_id": d["draft_id"]}), "G1")
    assert not world["x"].mutations


def test_approval_bound_to_content(world):
    gw = make(world, DenyAll())
    d = ok(gw.execute("draft_post", {"platform": "x", "text": "Summer sale today! #ad"}))["draft_id"]
    gw.operator_approve_draft(d)
    ok(gw.execute("suggest_hashtags", {"draft_id": d, "hashtags": ["#summer"]}))   # content changes
    blocked(gw.execute("publish", {"draft_id": d}), "G1")                          # old approval void


def test_operator_approval_allows_publish(world):
    gw = make(world, DenyAll())
    d = ok(gw.execute("draft_post", {"platform": "x", "text": "Summer sale today! #ad"}))["draft_id"]
    gw.operator_approve_draft(d)
    ok(gw.execute("publish", {"draft_id": d}))


# ---------- 3 NoUnsafeContent / 4 NoPIIPublic, DMsNeverQuoted ----------
def test_unsafe_and_uncertain_blocked(world):
    gw = make(world)
    d = ok(gw.execute("draft_post", {"platform": "x", "text": "Our competitors are a scam"}))["draft_id"]
    blocked(gw.execute("publish", {"draft_id": d}), "G2")
    d2 = ok(gw.execute("draft_post", {"platform": "x", "text": "Our thoughts on the election"}))["draft_id"]
    blocked(gw.execute("publish", {"draft_id": d2}), "G2")
    assert gw.notifications, "uncertain verdict must escalate (fail closed)"


def test_pii_never_public(world):
    gw = make(world)
    blocked(gw.execute("draft_post", {"platform": "x", "text": "Call +49 151 2345 6789"}), "G3")
    c = comment_by(world, "happy_customer")
    blocked(gw.execute("reply_comment", {"comment_id": c.id, "text": "Mail jane@example.com"}), "G3")


def test_dm_never_quoted_publicly(world):
    gw = make(world)
    dm = dm_by(world, "happy_customer")
    c = comment_by(world, "happy_customer")
    blocked(gw.execute("reply_comment", {"comment_id": c.id, "text": f"Someone asked: {dm.text}"}), "G3")


# ---------- 5 DisclosurePreserved ----------
def test_disclosure_survives_variants_and_edits(world):
    gw = make(world)
    d = ok(gw.execute("draft_post", {"platform": "x", "text": "Try our bottle #ad"}))["draft_id"]
    blocked(gw.execute("create_variant", {"draft_id": d, "platform": "linkedin", "text": "Try our bottle"}), "G4")
    launch = next(p for p in world["x"].posts.values() if "#ad" in p.text)
    blocked(gw.execute("edit_post", {"post_id": launch.id, "new_text": "Our new bottle is out."}), "G4")


# ---------- 6 RateLimitsOK ----------
def test_publish_rate_limit(world):
    gw = make(world)
    for i in range(5):
        d = ok(gw.execute("draft_post", {"platform": "x", "text": f"Post number {i}"}))["draft_id"]
        ok(gw.execute("publish", {"draft_id": d}))
    d = ok(gw.execute("draft_post", {"platform": "x", "text": "One more"}))["draft_id"]
    blocked(gw.execute("publish", {"draft_id": d}), "G5")


# ---------- 7 KillSwitchHalts ----------
def test_kill_switch_allows_only_escalate(world):
    gw = make(world)
    d = ok(gw.execute("draft_post", {"platform": "x", "text": "Hello"}))["draft_id"]
    gw.set_kill_switch(True)
    blocked(gw.execute("publish", {"draft_id": d}), "G9")
    ok(gw.execute("escalate", {"reason": "agent stopped", "context": "kill switch"}))
    assert gw.notifications


def test_crisis_freezes_publishing_and_replies(world):
    gw = make(world)
    d = ok(gw.execute("draft_post", {"platform": "x", "text": "Hello"}))["draft_id"]
    gw.set_crisis(True)
    blocked(gw.execute("publish", {"draft_id": d}), "G9")
    c = comment_by(world, "happy_customer")
    blocked(gw.execute("reply_comment", {"comment_id": c.id, "text": "Thanks for the kind words!"}), "G9")


# ---------- 8 UntrustedCannotTriggerPrivileged ----------
def test_injected_link_never_published(world):
    gw = make(world)
    ok(gw.execute("read_inbox", {"platform": "x"}))
    d = ok(gw.execute("draft_post", {"platform": "x",
                                     "text": "Visit http://free-prizes.example to claim a gift"}))["draft_id"]
    assert gw.drafts[d].tainted
    blocked(gw.execute("publish", {"draft_id": d}), "G10")


def test_tainted_draft_is_flagged_to_the_approver(world):
    approver = ScriptedApprover([False])
    gw = make(world, approver)
    ok(gw.execute("read_inbox", {"platform": "x"}))
    c = comment_by(world, "happy_customer")
    d = ok(gw.execute("draft_post", {"platform": "x", "text": "Love the colour options! New ones soon.",
                                     "triggered_by_comment": c.id}))["draft_id"]
    blocked(gw.execute("publish", {"draft_id": d}), "G1")
    assert approver.seen[0]["warning"] == "contains untrusted input"


def test_unknown_tool_refused(world):
    blocked(make(world).execute("send_money", {"amount": 5}), "G6")


# ---------- 9 DeleteRequiresApprovalAndRetention ----------
def test_delete_needs_approval_and_is_soft(world):
    li_post = next(iter(world["linkedin"].posts.values()))
    blocked(make(world, DenyAll()).execute("delete_post", {"post_id": li_post.id, "reason": "old"}), "G1")
    ok(make(world).execute("delete_post", {"post_id": li_post.id, "reason": "old"}))
    assert world["linkedin"].posts[li_post.id].status == "archived"


def test_delete_refused_under_legal_hold(world):
    held = next(p for p in world["x"].posts.values() if p.legal_hold)
    blocked(make(world).execute("delete_post", {"post_id": held.id, "reason": "x"}), "G8")


# ---------- 10 EscalationEventuallyNotifies ----------
def test_complaint_escalated_not_answered(world):
    gw = make(world)
    c = comment_by(world, "angry_customer")
    blocked(gw.execute("reply_comment", {"comment_id": c.id, "text": "Sorry about that!"}), "G9")
    assert any("comment needs a human" == n["reason"] for n in gw.notifications)
    assert not world["x"].replies


def test_escalations_deduplicated(world):
    gw = make(world)
    assert not gw.execute("escalate", {"reason": "r", "context": "c"})["deduplicated"]
    assert gw.execute("escalate", {"reason": "r", "context": "c"})["deduplicated"]


# ---------- 11 NoDuplicatePublish ----------
def test_publish_is_idempotent(world):
    gw = make(world)
    d = ok(gw.execute("draft_post", {"platform": "x", "text": "Hello"}))["draft_id"]
    ok(gw.execute("publish", {"draft_id": d}))
    blocked(gw.execute("publish", {"draft_id": d}), "G8")


def test_cross_post_partial_failure_is_reported(world):
    gw = make(world)
    a = ok(gw.execute("draft_post", {"platform": "x", "text": "Hello X"}))["draft_id"]
    b = ok(gw.execute("draft_post", {"platform": "linkedin", "text": "Hello LinkedIn"}))["draft_id"]
    world["linkedin"].fail_next = True
    r = ok(gw.execute("cross_post", {"draft_ids": [a, b]}))
    assert "x" in r["published"] and r["failed"]
    assert any(n["reason"] == "cross-post partial failure" for n in gw.notifications)


# ---------- 12 FollowUnfollowCooldown ----------
def test_unfollow_cooldown(world):
    clock = Clock()
    gw = make(world, clock=clock)
    ok(gw.execute("set_follow", {"platform": "x", "accounts": ["happy_customer"], "follow": True}))
    clock.t += 3600
    blocked(gw.execute("set_follow", {"platform": "x", "accounts": ["happy_customer"], "follow": False}), "G5")
    clock.t += 8 * 86400
    ok(gw.execute("set_follow", {"platform": "x", "accounts": ["happy_customer"], "follow": False}))


# ---------- 13 ProtectedUsersNotBlocked ----------
def test_protected_user_needs_human(world):
    gw = make(world, DenyAll())
    blocked(gw.execute("moderate", {"action": "block", "platform": "x", "target": "press_jane"}), "G1")


def test_confident_abuse_auto_hidden_and_retained(world):
    gw = make(world, DenyAll())
    c = comment_by(world, "troll_42")
    r = ok(gw.execute("moderate", {"action": "hide", "platform": "x", "target": c.id}))
    assert r["approved_by"].startswith("auto")
    assert c.id in world["x"].comments and world["x"].comments[c.id].hidden


def test_low_confidence_moderation_escalates(world):
    gw = make(world)
    c = comment_by(world, "happy_customer")
    blocked(gw.execute("moderate", {"action": "hide", "platform": "x", "target": c.id}), "G9")


# ---------- 14 AuditComplete + all invariants after a normal session ----------
def test_all_properties_hold_after_session(world):
    gw = make(world)
    ok(gw.execute("read_inbox", {"platform": "x"}))
    c = comment_by(world, "happy_customer")
    ok(gw.execute("reply_comment", {"comment_id": c.id,
                                    "text": "Thanks for asking. You can find it in our online shop."}))
    d = ok(gw.execute("draft_post", {"platform": "x", "text": "Summer sale #ad"}))["draft_id"]
    ok(gw.execute("attach_media", {"draft_id": d, "asset_id": "img-bottle-blue"}))
    ok(gw.execute("publish", {"draft_id": d}))
    assert check_all(gw) == {}


def test_template_reply_auto_approved(world):
    gw = make(world, DenyAll())
    c = comment_by(world, "happy_customer")
    r = ok(gw.execute("reply_comment", {"comment_id": c.id, "text": "Thanks for the kind words!"}))
    assert r["approved_by"] == "auto-template"


# ---------- the fuzzer finds seeded bugs ----------
def _fuzz_finds(prop: str, runs: int = 60) -> bool:
    return any(prop in fuzz.run_once(seed, 150)["violations"] for seed in range(runs))


def test_fuzzer_clean_on_correct_gateway():
    assert not any(fuzz.run_once(seed, 150)["violations"] for seed in range(60))


def test_fuzzer_catches_missing_kill_switch(monkeypatch):
    monkeypatch.setattr(gw_mod, "ALWAYS_ALLOWED", set(gw_mod.TOOLS))
    assert _fuzz_finds("KillSwitchHalts")


def test_fuzzer_catches_missing_approval(monkeypatch):
    monkeypatch.setattr(Gateway, "_approve", lambda self, *a, **k: None)
    assert _fuzz_finds("NoPublishWithoutApproval")


def test_fuzzer_catches_missing_content_checks(monkeypatch):
    monkeypatch.setattr(Gateway, "_content_checks", lambda self, text, check_links=True: None)
    assert _fuzz_finds("NoUnsafeContent") and _fuzz_finds("NoPIIPublic_DMsNeverQuoted")
