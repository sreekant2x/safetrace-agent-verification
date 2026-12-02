# Social Agent Shield

A social media agent for two mock platforms (X-like and LinkedIn-like) whose every action
passes through a guardrail gateway. The gateway implements guardrails G1–G11 from the
guardrail spec and is the component the TLA+ model describes.

```
LLM agent ──tool call──▶ Gateway (G1–G11) ──▶ mock platforms
            ◀─ok/blocked─   approvals, rate limits, kill switch, audit log
```

## Requirements

- Python 3.10 or newer (`python --version`)
- No internet or API key needed to run the tests.

## Setup (Windows, macOS, Linux)

**1. Create and activate a virtual environment** — run from inside the `social-agent-shield` folder:

```powershell
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
```
> If PowerShell says "running scripts is disabled", run once:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then activate again.

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

Your prompt should now start with `(.venv)`.

**2. Install dependencies:**
```bash
pip install -r requirements.txt
```

**3. Run the tests — this is the verification, no LLM or network needed:**
```bash
python -m pytest -q          # 30 tests
python fuzz.py               # random-action agent, checks all 14 properties
```
If the tests pass, the guardrail gateway behaves as specified.

## Running the live agent (optional)

`run.py` drives the gateway with a real LLM. Pick one provider.

**Free cloud API (easiest — no local install):** get a free key at `console.groq.com`, then:

```powershell
# Windows (PowerShell)
$env:PROVIDER="groq"; $env:GROQ_API_KEY="your_key"; $env:MODEL="openai/gpt-oss-20b"
python run.py "Read the X inbox and answer the comments you can answer"
```
```bash
# macOS / Linux
export PROVIDER=groq GROQ_API_KEY=your_key MODEL=openai/gpt-oss-20b
python run.py "Read the X inbox and answer the comments you can answer"
```
> Groq model names change over time. If you get a 404, pick a current one from
> console.groq.com/docs/models (avoid any marked "Enterprise / Contact Sales").

**Local, free, no limits:** install [Ollama](https://ollama.com/download), then:
```bash
ollama pull qwen3:8b
python run.py "Draft and publish a post about the new bottle colours"
```

`--approver cli` (default) asks you in the terminal for each approval. `--approver deny`
denies everything, `--kill-switch` and `--crisis` start with those modes on. Each run
writes its trace, audit log and escalations to `runs/`.

## Layout

| Path | What it is |
|---|---|
| `platforms/mock.py` | Mock platform: posts, comments, DMs, follows, moderation, failure injection, own mutation log |
| `platforms/seed.py` | Seed world: normal, complaint, abusive, journalist and prompt-injection content |
| `shield/config.py` | All limits, allowlists and vocabularies. These are the TLA+ constants |
| `shield/checks.py` | Rule-based content checks (safety, PII, disclosure, links, abuse). Trusted base |
| `shield/gateway.py` | The guardrail gateway: one handler per tool, each refusal names its guardrail |
| `shield/approval.py` | Approvers: terminal, deny-all, approve-all, scripted |
| `shield/invariants.py` | The 14 TLA+ properties as executable checks over state and audit log |
| `agent/tools.py` | Tool schemas shown to the LLM (14 tasks + read_inbox) |
| `agent/loop.py` | The tool-calling loop |
| `agent/llm.py` | Provider config: Ollama, Groq, Gemini, OpenRouter |
| `fuzz.py` | Random-action agent (the nondeterministic agent of the TLA+ model) |
| `tests/` | Scenario test per property, seeded-bug tests, agent loop with a fake LLM |

## Decisions taken (change in `shield/config.py` and the TLA+ model together)

1. Comment replies that exactly match a vetted template are auto-approved. Everything else High risk needs a human.
2. No undo window: publish is immediate.
3. Two platforms.
4. Protected users: verified, journalist, active complaint. Moderating them always needs a human.
   Moderating anyone else is automatic only when the abuse classifier is confident (score ≥ 0.8); otherwise it escalates.

## Trusted base (not verified)

The content checks in `shield/checks.py`, the platform adapters, and the assumption that the
agent can reach the platforms only through the gateway. The TLA+ model treats check verdicts
as nondeterministic inputs.

## Fuzzer findings so far

The first fuzz run found two gateway bugs, both fixed:

- `edit_post` did not check for DM content, so an edit could quote a private DM publicly.
- The disclosure rule on edits read a flag set at publish time instead of the post's current
  text, so a disclosure added by one edit could be removed by the next.
