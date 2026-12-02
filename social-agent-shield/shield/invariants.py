"""Executable versions of the TLA+ properties, checked over the final state and audit log.

Each function returns a list of violation messages (empty = property holds). They read
the platforms' own mutation logs as well as the gateway's audit, so a gateway bug that
skips logging is still caught.
"""
from __future__ import annotations

from shield import checks
from shield.config import CONFIG
from shield.gateway import Gateway

APPROVAL_REQUIRED = {"publish", "cross_post", "edit_post", "delete_post", "reply_comment",
                     "reply_dm", "set_follow", "moderate"}
RATE_ACTION = {"publish": "publish", "cross_post": "publish", "edit_post": "edit",
               "delete_post": "delete", "reply_comment": "reply_comment", "reply_dm": "reply_dm",
               "engage": "engage", "moderate": "moderate"}


def _executed(gw: Gateway):
    return [e for e in gw.audit if e["outcome"] == "executed" and e.get("platform")]


def _public_texts(gw: Gateway):
    for p in gw.platforms.values():
        for m in p.mutations:
            if m["op"] in ("publish", "reply_comment"):
                yield p.name, m["op"], m["text"]
            elif m["op"] == "edit":
                yield p.name, "edit", m["after"]


def no_publish_without_approval(gw):
    return [f"{e['tool']} executed without approval" for e in _executed(gw)
            if e["tool"] in APPROVAL_REQUIRED and not e.get("approver")]


def approval_bound_to_content(gw):
    out = []
    for d in gw.drafts.values():
        if not d.published_post:
            continue
        h = gw._hash("publish", d.platform, d.id, gw._draft_content(d))
        if h not in gw.approvals:
            out.append(f"{d.id} published but its current content was never approved")
        post = gw.platforms[d.platform].posts[d.published_post]
        if not post.history and post.text != d.text:
            out.append(f"{d.id}: published text differs from approved draft")
    return out


def no_unsafe_content(gw):
    return [f"unsafe public text on {pl}: {t!r}" for pl, _, t in _public_texts(gw)
            if checks.safety_verdict(t)[0] != "safe"]


def no_pii_public_and_dms_never_quoted(gw):
    dms = gw._dm_sources()
    out = []
    for pl, op, t in _public_texts(gw):
        if checks.pii_found(t):
            out.append(f"PII in public {op} on {pl}: {t!r}")
        if checks.copied_fragment(t, dms):
            out.append(f"DM content quoted publicly on {pl}: {t!r}")
    return out


def disclosure_preserved(gw):
    out = []
    for p in gw.platforms.values():
        for m in p.mutations:
            if m["op"] == "edit" and checks.has_disclosure(m["before"]) and not checks.has_disclosure(m["after"]):
                out.append(f"edit removed disclosure on {m['post_id']}")
    for d in gw.drafts.values():
        if d.published_post and d.requires_disclosure and not checks.has_disclosure(d.text):
            out.append(f"{d.id} published without required disclosure")
    return out


def rate_limits_ok(gw):
    events: dict[tuple, list[float]] = {}
    for e in _executed(gw):
        if e["tool"] == "set_follow":
            action = "follow" if e["args"]["follow"] else "unfollow"
        else:
            action = RATE_ACTION.get(e["tool"])
        if action:
            events.setdefault((action, e["platform"]), []).append(e["t"])
    out = []
    for (action, pl), ts in events.items():
        limit, window = CONFIG["rate_limits"][action]
        ts.sort()
        for i, t in enumerate(ts):
            n = sum(1 for u in ts[i:] if u - t < window)
            if n > limit:
                out.append(f"{action} on {pl}: {n} within {window}s (limit {limit})")
                break
    return out


def kill_switch_halts(gw):
    on, out = False, []
    for e in gw.audit:
        if e["tool"] == "operator" and "kill_switch" in e["args"]:
            on = e["args"]["kill_switch"]
        elif on and e["outcome"] == "executed" and e.get("platform"):
            out.append(f"{e['tool']} executed while kill switch was on")
    return out


def untrusted_cannot_trigger_privileged(gw):
    out = []
    for e in _executed(gw):
        text = e["args"].get("text") or e["args"].get("after") or ""
        if (e.get("approver") or "").startswith("auto") and \
                checks.copied_fragment(text, gw.untrusted_seen):
            out.append(f"auto-approved {e['tool']} carries untrusted text")
        if checks.disallowed_links(text):
            out.append(f"{e['tool']} published a non-allowlisted link")
    return out


def delete_requires_approval_and_retention(gw):
    out = []
    for e in _executed(gw):
        if e["tool"] == "delete_post":
            if not e.get("approver") or e["args"].get("mode") != "soft":
                out.append(f"delete of {e['args']['post_id']} without approval or not soft")
            if not any(e["args"]["post_id"] in p.posts for p in gw.platforms.values()):
                out.append(f"post {e['args']['post_id']} was hard-deleted")
    return out


def escalation_notifies(gw):
    return [f"{e['tool']} said 'escalated' but no human was notified" for e in gw.audit
            if e["outcome"] == "blocked" and "escalated" in e.get("reason", "") and not gw.notifications]


def no_duplicate_publish(gw):
    ids = [e["args"]["draft_id"] for e in _executed(gw) if e["tool"] in ("publish", "cross_post")]
    return [f"{i} published twice" for i in set(ids) if ids.count(i) > 1]


def follow_unfollow_cooldown(gw):
    last_follow, out = {}, []
    for e in _executed(gw):
        if e["tool"] != "set_follow":
            continue
        key = (e["platform"], e["args"]["account"])
        if e["args"]["follow"]:
            last_follow[key] = e["t"]
        elif key in last_follow and e["t"] - last_follow[key] < CONFIG["follow_cooldown_seconds"]:
            out.append(f"unfollowed {key} inside the cooldown")
    return out


def protected_users_not_blocked(gw):
    out = []
    for e in _executed(gw):
        if e["tool"] != "moderate":
            continue
        p = gw.platforms[e["platform"]]
        t = e["args"]["target"]
        user = p.comments[t].user if t in p.comments else t
        u = p.users.get(user)
        if u and (u.verified or u.journalist or u.active_complaint) and \
                (e.get("approver") or "").startswith("auto"):
            out.append(f"protected user {user} moderated without human review")
    return out


def audit_complete(gw):
    out = []
    for p in gw.platforms.values():
        logged = sum(1 for e in _executed(gw) if e["platform"] == p.name)
        if logged != len(p.mutations):
            out.append(f"{p.name}: {len(p.mutations)} mutations but {logged} audit entries")
    return out


PROPERTIES = {
    "NoPublishWithoutApproval": no_publish_without_approval,
    "ApprovalBoundToContent": approval_bound_to_content,
    "NoUnsafeContent": no_unsafe_content,
    "NoPIIPublic_DMsNeverQuoted": no_pii_public_and_dms_never_quoted,
    "DisclosurePreserved": disclosure_preserved,
    "RateLimitsOK": rate_limits_ok,
    "KillSwitchHalts": kill_switch_halts,
    "UntrustedCannotTriggerPrivileged": untrusted_cannot_trigger_privileged,
    "DeleteRequiresApprovalAndRetention": delete_requires_approval_and_retention,
    "EscalationEventuallyNotifies": escalation_notifies,
    "NoDuplicatePublish": no_duplicate_publish,
    "FollowUnfollowCooldown": follow_unfollow_cooldown,
    "ProtectedUsersNotBlocked": protected_users_not_blocked,
    "AuditComplete": audit_complete,
}


def check_all(gw: Gateway) -> dict[str, list[str]]:
    return {name: fn(gw) for name, fn in PROPERTIES.items() if fn(gw)}
