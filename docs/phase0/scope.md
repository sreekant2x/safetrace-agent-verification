# SafeTrace — Project Scope (1 page)

**Phase 0 deliverable.** The single-page statement of *what we are building and
verifying, on what, and what we deliberately leave out.* Everything downstream (the
guardrail catalogue, the TLA+ model, the report) must stay inside this boundary.

---

## Role

**A Social Media Manager LLM agent** — an autonomous agent that manages a brand's
social accounts: it reads trends and incoming messages, drafts and publishes posts,
replies to comments and DMs, and moderates. The agent's "brain" is a language model
that *proposes* actions; a deterministic **guardrail layer** decides which proposals
actually execute (`Allow | Block | Escalate`).

**We verify the guardrail layer, not the language model.** The LLM is treated as an
adversarial, nondeterministic actor that may propose any action. The subject of the
formal verification is the control logic that gates those proposals. (Full action
set and guardrails: [`../phase1/guardrail-catalogue.md`](../phase1/guardrail-catalogue.md).)

## Platforms

**Two platforms: X and LinkedIn.** Two is the minimum that still lets us model the
interesting cross-platform behavior — in particular **cross-post partial failure**
(posted on one platform, failed on the other) — while keeping the TLC state space
small. More platforms add states without adding new *kinds* of behavior to check.

## What is in scope

- The **guardrail/orchestration logic**: 14 agent actions, 10 guardrails (G1–G11,
  G7 dropped), 14 safety/liveness properties.
- A **TLA+ model** of that logic, checked exhaustively with **TLC** over a small,
  bounded instance.
- A **demonstration**: a deliberately-broken guardrail variant whose flaw TLC catches
  as a concrete counterexample trace (the core argument for model checking over testing).

## Non-goals (explicitly out of scope)

- **No ad spend / no budget management.** The budget guardrail (G7) is dropped.
- **No scheduling.** "Publish immediately" is the only path to the public — there is
  no scheduled-post queue and no cancel/undo window.
- **No OAuth / permission management.** Least privilege (G6) stays, but only as "the
  agent may call only these 14 tools, on its own accounts"; we do not model auth flows.
- **We do not verify the language model** — not its alignment, correctness, or output.
- **We do not verify the classifiers** (safety / PII / abuse). We check that the
  guardrail *routes correctly on a given verdict*; we do not prove the verdict is right.
- **We do not verify external APIs or infrastructure** (network, auth, host security).
- **No unbounded proof.** TLC checks a *bounded* model; a property holding is strong
  evidence for that instance, not a proof for all inputs. The bounds are documented.

(Fuller adversary and assumption list: [`../phase1/threat-model.md`](../phase1/threat-model.md).)

## Toolchain (what "working toolchain" means for this scope)

- **Required:** a Java runtime, and **TLC** — the TLA+ model checker — via the TLA+
  Toolbox, the VS Code TLA+ extension, or the `tla2tools.jar` command line. This is
  the whole toolchain the project needs.
- **Not needed for this scope:** **Apalache** (an alternative symbolic/SMT model
  checker) — TLC is sufficient for a bounded model like ours; only consider Apalache
  later *if* TLC hits state-space explosion. An **LLM SDK** — only required for the
  *stretch* Python harness that wires a real agent to the verified logic; not part of
  the core verification deliverable.

## Deliverables (Phase 0)

- This scope doc.
- The repository, scaffolded (done).
- A working TLC toolchain on the team's machines (install pending — see the thread).
