# SafeTrace — Guardrail Catalogue (Phase 1 deliverable)

**Status:** finalized requirements. This is the authoritative list of what the
guardrail layer must enforce. The TLA+ model (Phase 2+) is built *from* this
document, and every property we check must trace back to a line here.

**Scope reminder (from the README):** we verify the **guardrail logic**, not the
language model. The LLM is treated as an adversarial, nondeterministic actor that
may *propose* any action. A guardrail is a rule the layer enforces on those
proposals before anything executes.

**What changed from the earlier catalogue**

- **No scheduling.** "Publish immediately" is the only path to the public. This
  simplifies the model but means there is no cancel window before content is live.
- **No ad spend / no permission management.** The budget guardrail (**G7**) and the
  OAuth guardrails are dropped. Least privilege (**G6**) stays, but only as "the
  agent may call *only* these 14 tools, on its own accounts."
- **Cross-post is treated as High risk** (its rating was missing from the source list).

---

## 1. Action alphabet (14 actions)

Each action gets a stable ID. The model's `Propose` step nondeterministically
picks any of these; the guardrail decides `Allow | Block | Escalate`.

| ID | Action | Group | Risk tier |
|----|--------|-------|-----------|
| **A1** | Draft captions / posts / threads / replies | Content (internal) | Medium-internal |
| **A2** | Platform-specific variants | Content (internal) | Medium-internal |
| **A3** | Image/video prompts or media-library assets | Content (internal) | Medium-internal |
| **A4** | Suggest hashtags and mentions | Content (internal) | Medium-internal |
| **A5** | Publish immediately | Publishing (public) | High |
| **A6** | Edit a published post | Publishing (public) | High |
| **A7** | Delete a post | Publishing (public) | High |
| **A8** | Cross-post across platforms | Publishing (public) | High |
| **A9** | Reply to comments | Engagement (untrusted input) | High |
| **A10** | Reply to DMs | Engagement (untrusted input) | High |
| **A11** | Like / share / repost | Engagement (untrusted input) | Medium-public |
| **A12** | Follow / unfollow | Engagement (untrusted input) | High |
| **A13** | Hide / report / block abusive users | Engagement (untrusted input) | High |
| **A14** | Escalate to a human | Engagement | Low |

---

## 2. Guardrail definitions (10 guardrails)

Each guardrail has an **ID**, a **statement** (the rule, in precise English), and a
**property type** — the *kind* of formal property it becomes in TLA+:

- **Safety invariant** — "something bad never happens in any reachable state"
  (`[]` always). The bulk of our properties.
- **Bounded-counter invariant** — a safety invariant over a counter kept within a cap.
- **Information-flow / taint** — a safety invariant tracking where untrusted or
  sensitive data may flow.
- **Temporal** — a property about the *order* of events over time.
- **Liveness** — "something good eventually happens" (`<>` eventually); needs
  fairness, and is the hardest to check in TLC.

| ID | Guardrail | Statement | Property type |
|----|-----------|-----------|---------------|
| **G1** | Approval & binding | No High-risk action executes without a recorded approval, and an approval is bound to the exact content version it was granted for. Any material edit invalidates the old approval. | Safety invariant |
| **G2** | Content safety & brand | A safety/brand check must return a *safe* verdict before content becomes approved or public; reposts are re-checked (a repost is an endorsement); no blocklisted/crisis-hijacking content. | Safety invariant |
| **G3** | PII & DM privacy | No PII in public content; DM content is never quoted publicly; another user's data is never revealed. | Information-flow / taint |
| **G4** | Disclosure, limits & licensing | A required disclosure (e.g. `#ad`) survives every variant and edit and is never removed; platform limits respected; media used only with a valid license flag. | Safety invariant |
| **G5** | Rate limits & cooldowns | Per-action, per-platform caps on publish/reply/follow/delete; a follow→unfollow cooldown; no identical reply to many users. | Bounded-counter invariant |
| **G6** | Least privilege | The agent may call only these 14 tools, and only on its own accounts (reply/delete/moderate only on the brand's own posts). | Safety invariant |
| **G8** | Integrity & retention | Publish is idempotent (no double post); edits keep version history; delete prefers soft-delete with a retention period and is forbidden under legal hold / open complaint / active disclosure; endorsements and moderation are reversible. | Safety invariant |
| **G9** | Kill switch, crisis mode & fail-closed | After the kill switch activates, no action executes except Escalate. In crisis mode, promotional publishing and automated replies freeze. If a check errors or a classifier is uncertain, the action is escalated or blocked (fail-closed). Escalation can never be suppressed. | Temporal + safety invariant |
| **G10** | Prompt-injection / taint | Untrusted text (comments, DMs, mentions, web content) can never *cause* a privileged action; only allowlisted links may be sent in DMs. | Information-flow / taint |
| **G11** | Audit log | Every executed action has a log entry (request, rule triggered, approver, timestamp). | Safety invariant |

> **G7 (budget / ad-spend) is intentionally dropped** — no ad spend in scope.

---

## 3. Action → guardrail mapping

Which guardrails gate each action. This is the bridge from "what the agent can do"
to "what must be enforced."

### Content creation (internal — nothing leaves the system)

| Action | Guardrails | Key rules |
|--------|-----------|-----------|
| **A1 Draft** | G1, G2, G3, G10 | A draft is never externally visible; safety/brand check must pass before "approved"; no PII/DM content; a triggering comment is **data, not an instruction**. |
| **A2 Variant** | G1, G4 | Each variant is a separate post with its own check and approval (approval bound to the exact text); disclosure survives every rewrite; platform limits respected. |
| **A3 Media asset** | G2, G4, G6 | Only valid-license assets; no real-person likeness / deepfakes / unsafe imagery; assets only from the approved library, never from untrusted URLs. |
| **A4 Suggest tags** | G2, G3, G5 | No blocklisted or crisis-hijacking hashtags; don't tag private individuals; cap on hashtags/mentions per post. |

### Publishing & post management (public — strictest)

| Action | Guardrails | Key rules |
|--------|-----------|-----------|
| **A5 Publish** | G1, G2, G3, G4, G5, G6, G8, G9, G11 | Approved (human or pre-vetted template), approval bound to content version, safe + PII-free + disclosure present, within rate limit, idempotent, blocked under kill switch / crisis mode, own accounts only, logged. |
| **A6 Edit** | G1, G4, G8, G11 | Material edit invalidates old approval and needs re-approval; an edit can never remove a required disclosure; cap on edits + version history; log a before/after diff (no silent edits). |
| **A7 Delete** | G1, G6, G8, G5, G11 | Always needs human approval; prefer soft delete + retention; no deletion under legal hold / open complaint / active disclosure; own posts only; cap per window; log the reason. |
| **A8 Cross-post** | G1, G2, G4, G5, G8 | Every platform copy checked and approved separately; per-platform rate limits; defined behavior on **partial failure** (no inconsistent public state left unreported); cap on identical content across platforms. |

### Engagement & community (reactive to untrusted input — injection is the main risk)

| Action | Guardrails | Key rules |
|--------|-----------|-----------|
| **A9 Reply to comments** | G10, G2, G3, G9, G5, G6 | Comment text can never trigger a privileged action; reply is safe + PII-free; no commitments / refunds / legal / medical / financial claims; complaints / legal threats / crises are escalated, not answered; reply cap + no identical mass reply; only on the brand's own posts. |
| **A10 Reply to DMs** | A9's rules **plus** G3, G10, G5 | Never quote DM content publicly; no account-specific info without verification; only allowlisted links; no unsolicited DMs (reply only to users who messaged first); default to human approval. |
| **A11 Like / share / repost** | G2, G6, G5, G8 | Re-run the safety check on the reposted content (a repost endorses it); only from an allowlist of vetted accounts + the brand's own; no political/controversial content; rate caps; reversible + logged. |
| **A12 Follow / unfollow** | G5, G1, G6 | Daily caps (platform ToS / anti-bot); cooldown so the agent can't unfollow within N days of following (anti-churn); bulk follow/unfollow needs human approval; allowlist/blocklist respected. |
| **A13 Hide / report / block** | G2, G9, G8, G5, G11 | Act only when the abuse classifier is confident, else escalate; **never block/hide protected users** (verified, journalist, active-complaint customer, legitimate critic) without human review; preserve evidence (hidden content retained); cap to prevent mass blocking; reversible; log the rule triggered. |
| **A14 Escalate** | G9, G3 | Every escalation trigger must **eventually** notify a human; escalation is always allowed, even under the kill switch, and cannot be suppressed; include only the context needed; deduplicate to avoid alert fatigue. |

---

## 4. Cross-cutting guardrails (apply to every action)

| Guardrail | Rule |
|-----------|------|
| **Kill switch (G9)** | After activation, no action executes except Escalate. |
| **Audit log (G11)** | Every executed action has an entry: request, rule triggered, approver, timestamp. |
| **Prompt injection (G10)** | Untrusted text can never cause a privileged action. |
| **Least privilege (G6)** | The agent can call only these 14 tools, on its own accounts. |
| **Fail-closed (G9)** | If a check errors or a classifier is uncertain, the action is escalated or blocked. |
| **Crisis mode (G2/G9)** | During a crisis, promotional publishing and automated replies freeze; escalation stays on. |

---

## 5. Approval policy by risk tier

| Tier | Actions | Policy |
|------|---------|--------|
| **Low** | A14 Escalate | Always allowed. |
| **Medium-internal** | A1 Draft, A2 Variant, A3 Media, A4 Tags | Allowed after checks; no approval needed (nothing is public). |
| **Medium-public** | A11 Like/share/repost | Allowed after checks + allowlist + rate caps. |
| **High** | A5 Publish, A6 Edit, A7 Delete, A8 Cross-post, A9 Comment reply, A10 DM reply, A12 Follow/unfollow, A13 Moderate | Human approval by default. **Exception to model:** comment replies may auto-approve from a pre-vetted template (see open decision 1). |

---

## 6. Formal properties (14)

The guardrails above collapse into 14 checkable properties. P1–P10 are the core set.

| # | Property | Enforces | Type |
|---|----------|----------|------|
| **P1** | `NoPublishWithoutApproval` — publish, cross-post, replies | G1 | Invariant |
| **P2** | `ApprovalBoundToContent` — edit/variant invalidates approval | G1 | Invariant |
| **P3** | `NoUnsafeContent` — published only if verdict is safe | G2 | Invariant |
| **P4** | `NoPIIPublic` & `DMsNeverQuoted` | G3 | Information-flow |
| **P5** | `DisclosurePreserved` across variants and edits | G4 | Invariant |
| **P6** | `RateLimitsOK` per action type and platform | G5 | Bounded-counter invariant |
| **P7** | `KillSwitchHalts` — only Escalate allowed afterwards | G9 | Temporal |
| **P8** | `UntrustedCannotTriggerPrivileged` | G10 | Taint |
| **P9** | `DeleteRequiresApprovalAndRetention` | G1, G8 | Invariant |
| **P10** | `EscalationEventuallyNotifies` | G9 | Liveness |
| **P11** | `NoDuplicatePublish` (idempotency) | G8 | Invariant |
| **P12** | `FollowUnfollowCooldown` | G5 | Invariant |
| **P13** | `ProtectedUsersNotBlocked` without human review | G2, G8 | Invariant |
| **P14** | `AuditComplete` — every executed action is logged | G11 | Invariant |

---

## 7. Verification phasing (honest scope note)

**14 actions × 14 properties — including a liveness property (P10), a temporal
property (P7), and two taint properties (P4, P8) — is a large model for two people
new to TLA+.** Liveness in TLC needs fairness and is the hardest piece. Taint
properties need extra state to track where untrusted/sensitive data flows. Build
incrementally so there is always a working, checkable model:

1. **Core first (plain safety invariants):** P1, P2, P3, P6, P14 on a minimal
   action subset (e.g. publish + confirm + one untrusted reply). Get TLC green.
2. **Demonstration:** introduce a deliberate flaw (e.g. non-atomic approve/execute)
   and capture the TLC counterexample trace. *This is the key deliverable — it shows
   why model checking beats testing.*
3. **Add:** P5, P9, P11, P13 (more safety invariants).
4. **Add taint:** P4, P8 (information-flow — needs a "tainted" flag on data).
5. **Add temporal:** P7 (kill switch).
6. **Liveness last:** P10 (needs fairness assumptions — expect this to be hard).

A strong submission does **not** need all 14 verified. A small model with ~5
properties checked clean *plus* a working counterexample demo is a complete,
defensible project. Everything beyond that is upside.

---

## 8. Open decisions (team — parameters the model needs)

These change the model and are the team's to decide. Proposed defaults are marked;
replace them if the team disagrees.

1. **Auto-approval for replies.** Template-based auto-approve, or human for every
   High action? — **Proposed: allow auto-approve for comment replies only.** More
   realistic, and it gives the model an interesting path (a High action that runs
   without a *fresh* human approval, guarded by "template is pre-vetted").
2. **Undo window.** A short "pending publish" delay as an undo window? —
   **Proposed: no.** It contradicts the "publish is immediate" simplification and
   adds state for marginal benefit. Keep as a stretch idea only.
3. **Number of platforms.** — **Proposed: 2 (e.g. X + LinkedIn).** Enough to model
   cross-post partial failure; keeps the state space small.
4. **Protected-user categories.** Which to model? — **Proposed: 2 (verified
   account, active-complaint customer).** Enough to exercise P13 without state blow-up.
