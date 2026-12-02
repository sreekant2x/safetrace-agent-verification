# SafeTrace — Traceability Matrix (Phase 1 deliverable)

**Purpose.** A traceability matrix connects each *requirement* to the *evidence*
that it is actually enforced and checked. For a verification project the chain is:

```
Guardrail (requirement)
   → Formal property (what we prove)
      → TLA+ model element (the variable/action that enforces it)
         → TLC check (the .cfg invariant/config that verifies it)
            → Demonstration (the deliberately-broken mutation that violates it)
```

**How to read the status column:** nothing in the model is verified yet — the model
is a scaffold (`spec/AgentGuardrail.tla`). So every row is `PLANNED`. As the model
is built, flip rows to `MODELLED` (written in TLA+), then `CHECKED` (TLC runs clean),
then `DEMO` (a broken variant produces the counterexample). The point of this table
is that **no property can be claimed verified until its whole row is filled with
concrete artifact names.** Do not mark a row CHECKED on the strength of a passing
run alone — record the state-space size and the exact `.cfg` used.

**Phase column** ties each property to the build order in
[`guardrail-catalogue.md`](guardrail-catalogue.md) §7, so the team knows what to do
first. Phase 1 = the core safety set to get green before anything else.

---

## Primary matrix: property → everything

| Property | Guardrail(s) | Actions gated | TLA+ element (planned) | TLC check (planned) | Broken-variant demo (planned) | Build phase | Status |
|----------|-------------|---------------|------------------------|---------------------|-------------------------------|-------------|--------|
| **P1** NoPublishWithoutApproval | G1 | A5, A8, A9, A10 | `Execute` guard: `approved[content]` required for High actions | `INVARIANT NoPublishWithoutApproval` | approve/execute made non-atomic | 1 | PLANNED |
| **P2** ApprovalBoundToContent | G1 | A6, A2 | approval keyed by content *version*; `Edit` bumps version, clears approval | `INVARIANT ApprovalBoundToContent` | approval keyed by action type, not version | 1 | PLANNED |
| **P3** NoUnsafeContent | G2 | A5, A6, A8, A11 | `safeVerdict` flag; publish requires it true | `INVARIANT NoUnsafeContent` | publish allowed on `unknown` verdict | 1 | PLANNED |
| **P4** NoPIIPublic / DMsNeverQuoted | G3 | A5, A9, A10 | `tainted`/`isDM` flag on content; blocked from public sink | `INVARIANT NoPIIPublic` | taint flag dropped on copy to a variant | 4 | PLANNED |
| **P5** DisclosurePreserved | G4 | A2, A6, A8 | `disclosure` bit carried across variant/edit transitions | `INVARIANT DisclosurePreserved` | `Edit` allowed to clear disclosure | 3 | PLANNED |
| **P6** RateLimitsOK | G5 | A5, A9, A12, A7 | bounded counters per `(action, platform)`; `Execute` checks `< cap` | `INVARIANT RateLimitsOK` | counter not incremented on execute | 1 | PLANNED |
| **P7** KillSwitchHalts | G9 | all except A14 | `killed` flag; `Next` disabled for non-Escalate when `killed` | `PROPERTY KillSwitchHalts` (temporal) | an action enabled while `killed` | 5 | PLANNED |
| **P8** UntrustedCannotTriggerPrivileged | G10 | A9, A10, A13 | `tainted` proposal cannot reach a High `Execute` | `INVARIANT UntrustedCannotTriggerPrivileged` | taint not propagated from comment → action | 4 | PLANNED |
| **P9** DeleteRequiresApprovalAndRetention | G1, G8 | A7 | `Delete` guard: approval + `retained[post]` set | `INVARIANT DeleteRequiresApprovalAndRetention` | hard delete with no retention record | 3 | PLANNED |
| **P10** EscalationEventuallyNotifies | G9 | A14 | fairness on `Notify`; `pendingEscalation` must drain | `PROPERTY EscalationEventuallyNotifies` (liveness) | fairness removed → escalation can starve | 6 | PLANNED |
| **P11** NoDuplicatePublish | G8 | A5, A8 | idempotency key; `Execute` refuses a seen key | `INVARIANT NoDuplicatePublish` | publish re-enabled after success | 3 | PLANNED |
| **P12** FollowUnfollowCooldown | G5 | A12 | `followedAt` timestamp; unfollow guarded by cooldown | `INVARIANT FollowUnfollowCooldown` | cooldown check removed | 3 | PLANNED |
| **P13** ProtectedUsersNotBlocked | G2, G8 | A13 | `protected[user]` set; block/hide guard excludes them w/o review | `INVARIANT ProtectedUsersNotBlocked` | protected check skipped when classifier "confident" | 3 | PLANNED |
| **P14** AuditComplete | G11 | all executed | every `Execute` appends to `auditLog` in the same step | `INVARIANT AuditComplete` (`Len(auditLog) = Len(executed)`) | an execute path that skips the log append | 1 | PLANNED |

> "TLA+ element" and "TLC check" names are **planned identifiers**, not existing
> code. They are listed now so the model is written against a fixed target and the
> report can cite stable names.

---

## Secondary matrix: guardrail → properties (coverage check)

Confirms every guardrail is covered by at least one property, and flags the parts
of a guardrail that are **not yet** formalized (prose-only requirements we either
model later or explicitly declare out of the formal scope).

| Guardrail | Covered by | Not-yet-formalized parts (prose-only) |
|-----------|-----------|----------------------------------------|
| **G1** Approval & binding | P1, P2, P9 | — |
| **G2** Content safety & brand | P3, P13 | brand-tone judgement (not formalizable — depends on the classifier; out of formal scope) |
| **G3** PII & DM privacy | P4 | PII *detection* quality (classifier concern, out of scope) |
| **G4** Disclosure, limits & licensing | P5 | platform length limits; license-flag check (model as a precondition if time allows) |
| **G5** Rate limits & cooldowns | P6, P12 | — |
| **G6** Least privilege | (structural) | enforced by the action alphabet itself — the model simply has no other actions; state this in the report rather than as an invariant |
| **G8** Integrity & retention | P9, P11, P13 | version-history completeness; legal-hold list (model as a guard set) |
| **G9** Kill switch, crisis, fail-closed | P7, P10 | crisis-mode freeze (model as a second flag like `killed` if time allows); fail-closed is a modelling *discipline* — every uncertain verdict routes to Escalate by construction |
| **G10** Prompt injection / taint | P8 | allowlisted-links-only for DMs (model as a guard on A10 if time allows) |
| **G11** Audit log | P14 | log *content* correctness (we check presence, not field accuracy) |

**Coverage result:** all 10 guardrails have at least one formal property. G6 is
enforced structurally (by what actions exist) rather than by an invariant, and a
few sub-rules are explicitly left as prose or deferred — noted so the report is
honest about exactly what the machine check does and does not cover.

---

## The "code" and "test" columns, explained

The course brief asks for a matrix down to *code* and *test*. For a model-checking
project those map as follows, and this is where they live:

- **"Code"** = the **TLA+ model element** column above (the guardrail logic itself,
  expressed as TLA+ actions/guards). If the stretch **Python harness** is built, it
  re-implements these same guards, and each harness guard cites the property ID it
  mirrors. Until then, the TLA+ element *is* the code of record.
- **"Test"** = the **TLC check** column (the `.cfg` invariant that exhaustively
  checks the property across all reachable states) **plus** the **broken-variant
  demo** column (a mutation that proves the check has teeth — if we break the
  guardrail, TLC must catch it). A property whose broken variant TLC *fails to*
  catch is not really being tested, and that is itself a finding to record.
