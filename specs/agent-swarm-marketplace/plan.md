# Plan: Agent Swarm Marketplace (UC09)

Status: **APPROVED 5 Dec 17:35**, amended by D-006 (layout + React UI). **Path mapping in `decisions.md` D-006 overrides the paths below.** · Implements `spec.md` (approved 5 Dec 17:10) · Decisions: `decisions.md`.

## 1. Architecture overview

One Python service (FastAPI) runs in a **single container**. The marketplace core is the product, and agents
are plug-ins behind an `AgentRuntime` interface. Today they run in-process with timeouts. Tomorrow they could
be remote A2A services, with no change to the core.

```mermaid
flowchart LR
  subgraph UI["Web UI (static, served by FastAPI)"]
    U1[Submit objective] --- U2[Live swarm view] --- U3[Insight + review] --- U4[Audit + registry]
  end
  UI -- REST / SSE --> API[FastAPI API layer<br/>validation · security headers · trace id]

  API --> SUP[Swarm Supervisor<br/>lifecycle · budget · retry/replace · recruit/release · dissolve]
  SUP --> PLAN[Capability Planner<br/>rules + BM25 · optional LLM]
  SUP --> MATCH[Matcher<br/>eligibility filters → ranking]
  MATCH --> REG[(Registry<br/>A2A-style agent cards)]
  MATCH --> REP[(Reputation)]
  SUP --> BOARD[Task Board<br/>shared results]
  SUP --> BROKER[Delegation Broker<br/>agent→agent requests]
  SUP --> RT[Agent Runtime<br/>in-process, timeout-bounded]
  RT --> AG1[Agents ×10<br/>mostly deterministic]
  AG1 -- every access --> PEP[Policy Enforcement Point<br/>policy-as-code]
  BROKER --> PEP
  PEP --> EVD[(Synthetic evidence<br/>CSV / MD / JSON)]
  AG1 -. LLM calls .-> GW[LLM Gateway<br/>mock · replay · anthropic · openai · gemini · ollama<br/>budgets · redaction · logging]
  PLAN -.-> GW
  SUP --> CONS[Consolidator + Challenge<br/>risk insight]
  CONS --> REV[Review Service<br/>approve · reject · investigate]
  REV --> SUP
  SUP & MATCH & PEP & GW & REV --> AUD[(Audit Log<br/>append-only, hash-chained)]

  EVAL[(eval/expected_outcomes.json)] -. tests only .-> T[pytest]
```

### Data flow (one run)
1. **Intake.** `POST /api/swarms` with an objective → a swarm record is created (`forming`) and given a trace ID → `objective_submitted` is audited.
2. **Plan.** The planner scores catalogue capabilities against the objective (keyword rules + BM25 over capability
   descriptions and tags; with an LLM, it may propose others, but only from the catalogue, schema-validated) →
   required capabilities, each with a rationale and dependencies → `capabilities_planned`.
3. **Discover & select.** For each capability: candidates from the registry → hard filters (permission grant,
   input compatibility, domain, availability) → ranking → the top agent is selected and the next ones stay on
   standby. Every candidate's outcome and reason → `candidate_evaluated`, then `swarm_formed`.
4. **Delegate.** The supervisor builds a task contract per capability and runs the tasks in dependency order,
   in rounds. Independent tasks in a round run concurrently. Each run is bounded by `asyncio.wait_for`
   with a timeout.
5. **Collaborate.** Agents read the **task board** (prior results with evidence IDs) and post their results to it.
   An agent's result may include `capability_requests` (→ recruit via the matcher), `delegation_requests`
   (→ broker → policy check against the *original requester* → target agent) or `release_suggestions`.
6. **Adapt.** Timeout or error → retry once → replace with the standby agent → no agent left → capability gap.
   Budget checked every round.
7. **Consolidate.** The Evidence Challenge agent verifies citations. The consolidator merges findings, detects
   contradictions (same `claim_key`, different values), computes confidence and lists gaps and open questions.
   The result is a `RiskInsight` (version n) and the swarm moves to `awaiting_review`.
8. **Review.** Approve or reject → dissolve. Request further investigation → the reviewer's question is added
   → the planner computes a delta → new rounds → insight version n+1.
9. **Dissolve.** Agents are released, reputation is updated, `swarm_dissolved` is audited, and further tasks are refused.

### Swarm state machine
`forming → running → consolidating → awaiting_review → (investigating → running …) → dissolved`
Any state can move to `terminated` (cancelled or budget exhausted → partial insight → still reviewable → `dissolved`).

## 2. Key design decisions
| Topic | Decision | Why |
|---|---|---|
| Agent cards | Pydantic model shaped like an **A2A Agent Card** (`name`, `version`, `description`, `skills[]` → our capabilities, `defaultInputModes/OutputModes`, `securitySchemes` → our permissions), plus marketplace extensions (`x-cost`, `x-latency-ms`, `x-domains`, `x-limitations`) | Interoperability (NFR-5), extensibility score |
| Discovery | Pure-Python **BM25** over capability descriptions and tags + structured filters. Embedding scorer is a pluggable interface, not in the default path | Offline. No model download. Small image |
| Ranking | `score = 0.40·fit + 0.15·health + 0.20·reputation + 0.15·(1−cost_norm) + 0.10·(1−latency_norm)`. Weights in config. Breakdown stored | Explainable (FR-10, AC-4) |
| Agent runtime | In-process async with per-task timeout. The `AgentRuntime` protocol allows an HTTP/A2A runtime later | Single graded container (D-001) |
| LLM use | Only the planner (optional), consolidator narrative and challenge relevance check. All other agents are deterministic (pandas-free, stdlib `csv`) | Reliable, fast, offline tests |
| LLM providers | Implemented with **httpx** REST calls rather than SDKs. `mock` is the default | Fewer dependencies, smaller attack surface |
| Fault injection | `code/data/scenarios/runtime_conditions.json` defines environment conditions (e.g. agent X times out on its first 2 calls, health flips mid-run). Read by the runtime, not by the selection or reasoning code | Reproducible "conditions that appear only during execution". Not expected outcomes |
| Persistence | SQLite (`/app/var/swarm.db`, `:memory:` in tests) behind store interfaces | Zero-ops now, Postgres later |
| Audit | Table `audit_events(seq, swarm_id, trace_id, ts, type, actor, payload, prev_hash, hash)`, `hash = sha256(prev_hash ‖ canonical_json(record))`, per-swarm chain. SQLite triggers `RAISE(ABORT)` on UPDATE/DELETE | Tamper-evident (FR-33), append-only enforced in the DB |
| Live UI | Server-Sent Events from the audit stream. Vanilla JS, no build step | One port, no Node build in the image |
| Reputation | EWMA per agent (α = 0.3) over outcome signals, applied at dissolution | Learning (FR-36) |

## 3. Domain, agents and data

### Agents (10). Overlaps are deliberate.
| id | Capability(ies) | Notes |
|---|---|---|
| `ops-metrics-retriever` | `ops_metrics_retrieval` | Accurate, higher cost |
| `keyword-evidence-search` | `ops_metrics_retrieval`, `document_search` | Cheaper, lower fit. Standby/replacement |
| `process-bottleneck-analyzer` | `bottleneck_analysis` | Can request `data_quality_validation` when breaks concentrate in one file format (S2 trigger) |
| `change-correlation-agent` | `change_correlation` | One root-cause hypothesis. Times out in S3 (fault injection) |
| `release-impact-analyzer` | `change_correlation` | Alternate. Replacement in S3. May disagree (S3 conflict) |
| `risk-taxonomy-agent` | `risk_classification` | Maps findings to operational-risk event categories |
| `policy-controls-agent` | `policy_check` | Requests a restricted treasury policy (denied, S3) |
| `evidence-challenge-agent` | `evidence_challenge` | Citation and contradiction checks (LLM-optional) |
| `data-quality-agent` | `data_quality_validation` | Only recruited mid-run (S2) |
| `customer-account-lookup` | `customer_lookup` | Needs `pii.read`, which is never granted → always ineligible (AC-3) |
| *(none)* | `staffing_forecast` | Deliberate capability gap (S3, AC-8) |

### Data files (synthetic, generated by us, see FR-41–44)
```
code/data/registry/       agents.json (cards), capabilities.json, agent_capabilities.csv,
                          permissions.json, tools.json, health.json
code/data/policy/         policies.yaml   (grants: agent → permissions; resource → required permission)
code/data/evidence/       wire_stp_daily.csv, queue_backlog.csv, change_log.csv, incidents.csv,
                          recon_breaks.csv, counterparty_files.csv, sla_breaches.csv, controls.csv,
                          sla_policy.md, runbook_wire_repair.md, restricted/treasury_liquidity_policy.md,
                          noise/ (unrelated marketing KPIs, old incidents = false leads)
code/data/scenarios/      scenarios.json (objective text only), runtime_conditions.json
code/data/DATA_DICTIONARY.md
eval/expected_outcomes.json   ← evaluation-only, outside code/src. Never read by the marketplace (AC-19)
```
The dataset follows the organisers' prompt. A seeded generator makes the CSVs reproducible. The JSON and
markdown are hand-authored. A validator checks foreign keys, permissions and scenario/eval consistency.

## 4. Exact files to create / modify

### Create: application (`code/src/swarm/`)
| File | Responsibility | FR |
|---|---|---|
| `config.py` | Env settings (pydantic-settings-free: `os.environ` + dataclass) | 46 |
| `observability.py` | Trace-ID contextvar, JSON log formatter | NFR-6 |
| `models/cards.py` | `AgentCard`, `Capability`, `Permission`, `Tool` | 1, 5 |
| `models/tasks.py` | `Objective`, `TaskContract`, `TaskStatus`, `AgentResult`, `Finding`, requests | 13–18 |
| `models/insight.py` | `RiskInsight`, `Contradiction`, `Gap`, `ReviewAction` | 27–31 |
| `models/swarm.py` | `Swarm`, `SwarmState`, `Budget` | 12, 26, 35 |
| `storage/db.py` | SQLite connection, schema, append-only triggers | — |
| `registry/store.py` | `RegistryStore` protocol + SQLite impl, publish/update/status | 1–4 |
| `registry/validation.py` | Card validation against catalogue and permissions | 2 |
| `registry/search.py` | BM25 index + structured filters | 4, 8 |
| `planner/planner.py` | Required capabilities + rationale + dependencies, optional LLM | 6–7 |
| `matching/eligibility.py` | Hard filters with reason codes | 9 |
| `matching/ranking.py` | Weighted score + breakdown | 10 |
| `matching/selector.py` | Select / standby / reject per capability | 11–12 |
| `policy/engine.py` | `PolicyEngine` (PEP): `check(requester, resource, on_behalf_of)` | 19–20 |
| `evidence/store.py` | Read-only evidence access, only via PEP-gated tool functions | 7, 21 |
| `agents/base.py` | `Agent` protocol, `AgentContext` (gated tools, board, LLM) | 13 |
| `agents/runtime.py` | `AgentRuntime` protocol + in-process impl (timeouts, fault injection) | 14, 22 |
| `agents/impl/*.py` | 10 agent handlers (one file each) | 6 |
| `agents/catalog.py` | Maps card id → handler (only place a handler is bound) | NFR-4 |
| `swarm/board.py` | Task board | 15 |
| `swarm/broker.py` | Delegation broker (PEP on the original requester) | 18, 20 |
| `swarm/budget.py` | Budget tracking and exhaustion | 26 |
| `swarm/supervisor.py` | Lifecycle, rounds, retry/replace/gap, recruit/release, dissolve | 12–17, 22–26, 35 |
| `consolidation/consolidator.py` | Merge, contradiction detection, confidence, gaps | 25, 27 |
| `consolidation/challenge.py` | Citation existence and relevance checks (used by the challenge agent) | 28 |
| `review/service.py` | Review queue and actions, reopen | 29–31 |
| `audit/log.py` | Append, hash chain, verify, export | 32–34 |
| `learning/reputation.py` | EWMA updates and reads | 36 |
| `llm/gateway.py` | Provider selection, budgets, redaction, audit, fallback to mock | 37–39 |
| `llm/providers/{mock,replay,anthropic,openai,gemini,ollama}.py` | Providers | 37 |
| `llm/prompts.py` | Versioned prompt templates (documented for Req 17) | — |
| `api/app.py` | FastAPI app, middleware (security headers, body size limit, trace ID), `/health` | 45 |
| `api/routes.py` | Registry, capabilities, scenarios, swarms, review, audit, SSE, LLM mode | 40 |
| `ui/static/{index.html,app.js,styles.css}` | Web UI (`textContent` only, no `innerHTML` with data) | 40 |

### Create: data, tools, tests, deploy, docs
| Path | Purpose |
|---|---|
| `code/data/**` and `eval/expected_outcomes.json` | Dataset (§3) |
| `code/tools/generate_dataset.py` | Seeded generator for the evidence CSVs |
| `code/tools/validate_dataset.py` | Referential and consistency validator (also run in tests) |
| `code/tools/record_replay.py` | Records a live-LLM run into `code/data/replay/*.json` |
| `code/requirements.txt` | `fastapi`, `uvicorn`, `pydantic`, `pyyaml`, `httpx`, `pytest` (pinned) |
| `code/test/conftest.py` + `test_*.py` | See §7 |
| `pytest.ini` (repo root) | `testpaths = code/test`, `pythonpath = code/src` |
| `Dockerfile` (replace placeholder), `.dockerignore` | Single image (§6) |
| `deploy/docker-compose.yml` | *Optional stretch:* production topology (internal network + gateway egress) |
| `artifacts/arch/architecture.md` (+ exported `architecture.svg` if time allows) | Diagram + data flow (Req 16) |
| `artifacts/docs/ai-models-prompts-safeguards.md` | Req 17 |
| `artifacts/docs/test-results.md` | Req 18, generated from the pytest run + known limitations |
| `artifacts/docs/two-page-summary.md` | Req 20 |
| `THIRD_PARTY_LICENSES.md` | Dependencies and licenses (guideline) |
| `docs/CodeItOn_LT_Demo_UC09_Team45_2026.pptx` | Deck (team) |

### Modify
| File | Change |
|---|---|
| `README.md` | Replace with our own (keep the section headings). Delete the template-only sections |
| `.env.example` | `APP_PORT`, `LLM_PROVIDER=mock`, `LLM_MODEL`, `ANTHROPIC_API_KEY=`, `OPENAI_API_KEY=`, `GEMINI_API_KEY=`, `OLLAMA_BASE_URL`, `LLM_MAX_CALLS_PER_SWARM`, `LLM_MAX_TOKENS_PER_SWARM`, `DB_PATH`, `LOG_LEVEL` |
| `.gitignore` | Add `var/`, `*.db`, `.pytest_cache/` |
| `artifacts/demo/DEMO.md` | Demo link |
| Delete | Placeholder READMEs in `code/src`, `code/test`, `artifacts/arch`, `artifacts/demo` |

**Never touched:** `docs/Use case/`, `docs/Data and FAQs/`, `docs/Presentation template/`, `submission.yaml`, `.github/`.

## 5. Existing code / utilities to reuse
- The repo has no application code yet. We reuse the organisers' **`.github/scripts/self-check.sh`** as our
  acceptance gate for AC-20, and keep the existing `.env.example` and `.gitignore` conventions.
- Standard library where possible: `sqlite3`, `hashlib`, `csv`, `asyncio`, `json`, `contextvars`, `logging`.
- FastAPI / Pydantic for validation and OpenAPI docs (`/docs`, free API documentation for judges).
- The A2A Agent Card shape as a public standard, rather than inventing a card format.

## 6. How the evaluation constraints are met
| Constraint (workflow.md) | How |
|---|---|
| 1 Dockerfile builds from a fresh clone | `python:3.12-slim`. COPY only committed files (`code/`, `eval/`, `pytest.ini`). Pinned requirements |
| 2 0.0.0.0 + EXPOSE + `/health` | `uvicorn swarm.api.app:app --host 0.0.0.0 --port 8080`, `EXPOSE 8080`, `HEALTHCHECK` via `python -c urllib…` |
| 3 Offline tests in the image | `pytest` in requirements. `LLM_PROVIDER=mock` default. No network calls in tests (autouse fixture blocks sockets) |
| 4 Starts with `.env.example` only | Every variable has a safe default. Empty keys → mock |
| 5 Eval file isolated | `eval/` outside `code/src`. An AST test asserts no `swarm.*` module references it |
| 6 Artifacts | §4 docs rows |
| 7 Brief deliverables | §4 docs rows |
| 8 Single image | Everything runs in-process. Compose is optional |
| Good practice | Non-root `USER app`, `.dockerignore`, small image, writable `/app/var` only |

## 7. Security, compliance and risk design

### STRIDE threat model
| Threat | Example | Mitigation |
|---|---|---|
| **S**poofing | An agent claims another agent's identity or capability | Cards are validated at publish. Capability ids must exist in the catalogue. Handler binding happens only in `agents/catalog.py`. Real agent identity (mTLS/signed cards) is a documented next step |
| **T**ampering | Audit records altered | Hash chain + DB triggers block UPDATE/DELETE. `/audit/verify` |
| **R**epudiation | "The reviewer never approved that" | Reviewer name, action, comment and timestamp are hash-chained |
| **I**nformation disclosure | Restricted policy leaked via a brokered request. Secrets in logs | PEP checks the original requester. Redaction in the gateway and logger. Keys are never logged |
| **D**enial of service | Retry loops, runaway LLM spend | Swarm budget, per-task timeouts, body-size limit, LLM call and token caps |
| **E**levation of privilege | An agent obtains a permission it doesn't have | Deny-by-default policy. Grants only in `policies.yaml`. Hard eligibility filter |

### OWASP Top 10 for LLM Applications (2025) mapping
| Risk | Mitigation |
|---|---|
| LLM01 Prompt injection | Evidence is wrapped as delimited data. The system prompt states that data is not instructions. A planted injection in the evidence is tested (E12) |
| LLM02 Sensitive info disclosure | Synthetic data only. Redaction. PII agent is never eligible |
| LLM03 Supply chain | Few pinned dependencies. Licenses listed. Slim base image |
| LLM04 Data/model poisoning | Read-only evidence. Card validation |
| LLM05 Improper output handling | All LLM output parsed into Pydantic schemas. UI renders with `textContent` |
| LLM06 Excessive agency | Agents have only gated, read-only tools. No actions. Human makes the final decision |
| LLM07 System prompt leakage | Prompts contain no secrets. Prompts are documented openly (Req 17) |
| LLM08 Vector/embedding weaknesses | No vector store in the default path |
| LLM09 Misinformation | Citation verification. Unsupported claims flagged. Confidence shown |
| LLM10 Unbounded consumption | Per-swarm call and token budgets, timeouts |

### Compliance alignment (summary level, not a certification)
NIST AI RMF: **Govern** (policies-as-code, human authority), **Map** (capability planning rationale),
**Measure** (confidence, challenge results, reputation), **Manage** (budgets, escalation, audit, dissolution).

## 8. Testing & verification strategy

Tests are written with each task (test-first where practical). An autouse fixture blocks network sockets,
and the tests use a temporary SQLite database and `LLM_PROVIDER=mock`.

| Test file | Covers |
|---|---|
| `test_registry.py` | AC-1 (publish, validate, search, status) |
| `test_planner.py` | AC-2 (capabilities + rationale per scenario) |
| `test_matching.py` | AC-3, AC-4, AC-16 (eligibility reasons, score breakdown, reputation effect) |
| `test_policy.py` | AC-10 (direct + brokered denial, deny-by-default) |
| `test_supervisor.py` | AC-5, AC-7, AC-15, AC-18 (contracts, transitions, retry→replace, dissolve, budget) |
| `test_scenarios.py` | AC-2, AC-6, AC-8, AC-9, AC-11, AC-12, AC-17. Runs S1–S3 end to end and compares with `eval/expected_outcomes.json` (**only tests read it**) |
| `test_consolidation.py` | AC-9, AC-11, AC-12 (contradictions, unsupported claims, sections) |
| `test_review.py` | AC-13 (three actions, versioning, no final without a decision) |
| `test_audit.py` | AC-14 (event coverage, verify passes, tamper detected) |
| `test_llm_gateway.py` | E11 fallback, budgets, redaction, mock determinism |
| `test_security.py` | E12 prompt-injection evidence ignored, security headers, body limit |
| `test_dataset.py` | AC-19 (validator passes, AST check: no eval reference in `code/src`) |
| `test_api.py` | `/health`, main endpoints, SSE stream starts |

**Verification commands**
```bash
python -m pytest -q                                              # local, every task
docker build -t uc09 . && docker run --rm --network=none uc09 python -m pytest -q   # AC-20
docker run --rm -p 8080:8080 --env-file .env.example uc09 &  curl -f localhost:8080/health
bash .github/scripts/self-check.sh                               # Phase 5
```
**Manual:** AC-21 (UI walkthrough of S1–S3, recorded for the demo video) and AC-22 (deliverables checklist).

## 9. Delivery plan & parallel tracks (time-boxed, IST)
| Window | Claude (core, `feat/marketplace`) | Parallel for teammates |
|---|---|---|
| 17:30–19:30 | Skeleton (Dockerfile, `/health`, pytest) → models → dataset + validator | Dataset review, deck copy |
| 19:30–23:00 | Registry, planner, matching, policy, audit | UI mock-ups against the API contract |
| 23:00–02:00 | Agents, runtime, supervisor, broker, consolidation, review, reputation | UI build |
| 02:00–03:30 | LLM gateway + providers, API + SSE, UI integration | Two-page summary, deck |
| 03:30–05:00 | Scenario tests green, Docker + self-check, docs (Req 17/18), README | Demo video recording |
| 05:00–06:00 | Buffer, final audit (Phase 5), push by **05:45** | Demo link in DEMO.md |

**Cut order if behind** (keeps the 50% weighted on discovery and adaptability): Compose file → real-provider
adapters beyond one → SSE (fall back to polling) → reputation UI (keep the logic) → svg diagram export.

## 10. Risks
| Risk | Mitigation |
|---|---|
| The grader's build has no internet for `pip install` | Few pinned dependencies. Note it in the README. Same exposure as every team |
| Time overrun | Skeleton first, so the repo is always submittable. Cut list above |
| Live LLM flakiness on stage | Mock/replay modes. The UI shows the mode |
| Scope creep from parallel contributors | API contract frozen after Task "API routes". Changes go via `decisions.md` |
