# Phase 1 — Requirements & Guardrail Catalogue

This folder is the Phase 1 deliverable of the SafeTrace roadmap: the **finalized
requirements** the TLA+ model is built from. Everything here is prose/tables — no
model is verified yet; that is Phase 2+.

| File | What it is |
|------|------------|
| [`guardrail-catalogue.md`](guardrail-catalogue.md) | The authoritative list: 14 agent actions, 10 guardrails (G1–G11, G7 dropped), each formalized with an ID, statement, and property type; risk tiers; approval policy; the 14 formal properties; a build-order plan; and the open team decisions. |
| [`traceability-matrix.md`](traceability-matrix.md) | The chain from each guardrail → formal property → TLA+ element → TLC check → broken-variant demo, plus a coverage check that every guardrail maps to a property. Explains where the brief's "code" and "test" columns live for a model-checking project. |
| [`threat-model.md`](threat-model.md) | Who the adversary is (untrusted LLM, prompt injection, wrong classifier verdicts, ordering races, kill-switch bypass), the trust boundary, and the assumptions the guarantee rests on. |

**Read order:** catalogue → threat model → traceability matrix.

**Open team decisions** (needed before the model is parameterized) are in
[`guardrail-catalogue.md`](guardrail-catalogue.md) §8, each with a proposed default.
