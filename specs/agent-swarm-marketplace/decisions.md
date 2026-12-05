# Decisions log: agent-swarm-marketplace

## D-001 · Phase 0 review of the external design advice (5 Dec, 16:40)

A teammate shared a design write-up. Each claim was checked against the problem statement (PDF),
`Challenge Overview.md` and the participant guide (`README.md`, placeholder `Dockerfile`, `self-check.sh`).

### Keep (correct and well aligned with the scoring)
| Advice | Grounding |
|---|---|
| Escalating failure policy: retry once → replace with next-best agent → record capability gap → human | Req 9; "collaboration & adaptability" is 25% of the score |
| Don't simulate a bank. Use static synthetic CSV/JSON evidence. The marketplace is the product | PDF: "focus is not on building a single intelligent agent" |
| Agent cards modelled on A2A Agent Cards | Req 1; "technical design & extensibility" |
| Matching: capability fit + I/O compatibility + permission (hard filter) + health + cost/latency, with selection *and rejection* reasons logged | Req 3, 11 |
| Agents recruit mid-run via `request_capability` | Req 5; "changing need" scenario |
| Swarm budget object (rounds, retries, deadline, cost), enforced in code | Bounded execution, OWASP LLM "unbounded consumption" |
| Shared task board + brokered agent-to-agent requests | Req 5 |
| No confused-deputy leaks: restricted data requests are re-checked against the *requester's* permissions | Req 7, 9; governance |
| LLM modes switched by env var, including offline mode; per-swarm token/call caps; key in `.env` only | PDF constraint: "provide a local or fallback demonstration path" |
| Agents have no internet. Validation means checking claims against local evidence IDs. One logged LLM gateway | Req 7, 8 |
| Mostly deterministic agents, LLM only where it adds value | Reliability, offline tests |
| Deliberate capability gap, ineligible-but-relevant agent, timeout, conflict, restricted source | Required by the data-generation prompt |
| Eval-only expected-outcomes file | Challenge Overview §3 |

### Corrected
| Advice | Problem | Correction |
|---|---|---|
| "Docker isn't required" | It's true the PDF doesn't mention it, but the participant guide makes it mandatory and the grader builds it | Docker is required (user confirmed) |
| "Organisers will provide the synthetic enterprise-risk dataset" | The PDF says this, but `Challenge Overview.md` provides a *generation prompt*, and the data README table is empty | We generate the dataset ourselves (user confirmed) |
| Hackathon is 5–6 Dec from 9:30 am; schedule starts 4:30 PM | The brochure image isn't the schedule | 16:00 Sat → 06:00 Sun (user confirmed) |
| Docker Compose + one container per agent + Ollama container as the main path | The grader builds and runs **one image** from the root `Dockerfile`, with tests run `--network=none`. Compose isn't used. Ollama plus model weights bloats the image and can't download offline | Single image runs everything. Agents run in-process with timeouts behind an interface that *could* be a container or service. Compose is an optional "production topology" extra. The offline path is `mock`/`replay` mode, with Ollama only as an optional provider |
| "Embeddings plus tags" for matching | An embedding model needs downloading, which breaks offline builds and tests | Hybrid lexical (BM25/TF-IDF, offline) + structured filters. Embeddings are a pluggable optional scorer |
| Streamlit for the UI | It's a second server/port, and it has no clean `/health` | UI served by FastAPI on the same port (8080) as the API and `/health` (pending Q1) |
| `LLM_PROVIDER=replay` "so the demo can't fail on stage" | Fine as a fallback, but passing off replay as live would mislead judges | The UI shows the active mode. Replay is disclosed |
| Tests, deck, two-page summary, model/prompt doc, licenses not in the schedule | Graded (tests_present, Req 17/18/20, licenses guideline) | Tests are written with every task. Docs get time-boxed tasks |
| "Learn from one another" not addressed | PDF expected outcome | Agent reputation/quality scores updated from each run's outcomes and reviewer actions, then fed back into matching |

### Domain
The team chose **operational efficiency** (banking operations). This is listed in the PDF as "operational
optimization challenges". The required output is still a *risk insight* (evidence, confidence, contradictions,
open questions), so each insight ends with an operational-risk classification **and** an optimisation recommendation.

## D-002 · Phase 0 questions resolved with defaults (5 Dec, 16:55)
The user approved Phase 0 and said to proceed without answering the questions individually, so the defaults apply:
1. Stack: Python 3.12, FastAPI, Pydantic v2, SQLite, pytest. UI served by FastAPI on port 8080.
2. LLM: provider-agnostic gateway. Default `mock` (offline, deterministic). The live provider depends on which key the team has (still to confirm before the demo).
3. Domain: banking payment operations, operational efficiency. Three scenarios: STP-rate drop, reconciliation-break spike (mid-run recruit), SLA breach (timeout + conflict + restricted policy).
4. Agents: 8, deliberately overlapping, including one ineligible agent (needs PII permission) and one capability gap (staffing forecast).
5. Team split: Claude builds the core on `feat/marketplace`. Tasks are planned so teammates can take dataset / UI / docs in parallel.

## D-003 · Two audit trails (5 Dec, 16:55)
- `WORKLOG.md`: the team's development audit trail (who did what, when, approvals).
- Application audit trail (Req 11): runtime, append-only, hash-chained log of agent activity. Specified in `spec.md`.

## D-004 · Agent count 8 → 10 (5 Dec, 17:25, approved with plan 17:35)
The plan adds `release-impact-analyzer` (an alternate `change_correlation` agent, needed for the S3 replacement and
conflict) and `data-quality-agent` (the mid-run recruit in S2). Both scenario behaviours need a real second agent.
The spec allows about 8–15 agents.

## D-005 · Team mode: Claude implements, members commit (5 Dec, 18:00)
Teammates won't write code by hand. Claude implements every task. Each member runs their own Claude Code session
for the tasks assigned to them in `tasks.md`, so the commits carry their own git identity and every member has a
visible contribution. Saying their name triggers the "Team session protocol" in `workflow.md`. Claude asks before
every push so the team can coordinate. Claude never commits under the identity of someone who isn't running the
session. This supersedes the parallel-tracks idea from the handoff (WORKLOG #11).

## D-006 · Adopt Anvesh's folder layout + React UI (5 Dec, 18:25)
Commit `a9ef18e` (Anvesh) set up a layout and a React frontend. We adopt both and fix the problems in T1.
The plan's paths are mapped as follows (this mapping overrides `plan.md` §4):

| plan.md path | Actual path |
|---|---|
| `code/src/swarm/` (package `swarm`) | `code/src/backend/` (package `backend`) |
| `swarm/config.py`, `observability.py` | `backend/config.py`, `backend/observability.py` |
| `models/*` | `backend/models/*` |
| `storage/db.py` | `backend/storage/db.py` |
| `audit/log.py`, `policy/engine.py` | `backend/governance/audit.py`, `backend/governance/policy.py` |
| `registry/*`, `planner/*`, `matching/*`, `learning/*` | `backend/core/registry/*`, `backend/core/planner.py`, `backend/core/matching/*`, `backend/core/reputation.py` |
| `swarm/{board,broker,budget,supervisor}.py` | `backend/core/{board,broker,budget,supervisor}.py` |
| `consolidation/*`, `review/service.py` | `backend/core/consolidation/*`, `backend/core/review.py` |
| `evidence/store.py` (gated tools) | `backend/tools/evidence.py` |
| `agents/*`, `llm/*`, `api/*` | `backend/agents/*`, `backend/llm/*`, `backend/api/*` |
| `ui/static/*` (vanilla) | `code/src/frontend/` (React + Vite + Tailwind + React Flow). Built in a Node stage of the Dockerfile; FastAPI serves `dist/` on port 8080 |
| `code/data/registry/`, `code/data/policy/` | `code/data/marketplace/` (typo `marketplce` fixed) |
| `code/data/evidence/` | `code/data/operations/` |
| `code/tools/*.py` | `code/scripts/*.py` |

Fixes in T1: `code/requirements.txt` re-encoded UTF-16 → UTF-8 and trimmed from a full `pip freeze` to direct
dependencies only. `marketplce` renamed.

## D-007 · Solo mode (5 Dec, 18:25)
The teammates won't take part in the build. sourya-guha builds everything with Claude, **one task per approval**.
Every commit is made as sourya-guha. Claude never pushes; sourya-guha pushes. This supersedes D-005. The deleted
planning docs (`fa0e296`, Anvesh) were restored in a revert commit, with history kept intact.
