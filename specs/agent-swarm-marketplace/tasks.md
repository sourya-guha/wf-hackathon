# Tasks: Agent Swarm Marketplace (UC09)

Status: **APPROVED 5 Dec 17:50** · Implements `plan.md` (approved 5 Dec 17:35).
Rules: one task at a time. Each task is verified by its **Verify** command, then marked `[x]` and logged in `WORKLOG.md`.
`[hard]` = switch to the most capable model and high effort (see `workflow.md`). Who owns each task: see "Team assignment" at the bottom (supersedes the Owner labels). **Owner** `C` = Claude,
`T` = a teammate can take it in parallel (Claude reviews it). Default verify: `python -m pytest -q` (run from the repo root).

## M1 · Submittable skeleton (target 18:15)
- [x] **T1: Branch + project scaffold.** _(Done 18:40 on `main` per D-007, no branch. Layout per D-006.)_ Create branch `feat/marketplace`, `code/requirements.txt` (pinned), `pytest.ini`,
  the `code/src/swarm/` package with `config.py` and `observability.py`, `.gitignore` additions, `.env.example` variables.
  Owner C · Covers FR-46, NFR-6 · Verify: `python -c "import sys; sys.path.insert(0,'code/src'); import swarm.config"`
- [x] **T2: FastAPI app + `/health` + security middleware.** _(Done 19:00)_ `api/app.py` (security headers, body-size limit, trace-ID
  middleware). `test_api.py` covers health and headers. Network-blocking autouse fixture in `conftest.py`.
  Owner C · Covers FR-45, NFR-2 · Verify: pytest
- [ ] **T3: Dockerfile + `.dockerignore`.** Replace the placeholder: slim image, non-root user, `HEALTHCHECK`, `EXPOSE 8080`.
  Delete the `code/src` and `code/test` placeholder READMEs.
  Owner C · Covers AC-20 · Verify: `docker build -t uc09 . && docker run --rm --network=none uc09 python -m pytest -q`,
  then run the container and `curl -f localhost:8080/health`

## M2 · Data foundation (target 19:45)
- [ ] **T4: Domain models.** `models/cards.py`, `tasks.py`, `insight.py`, `swarm.py` (Pydantic v2, A2A-shaped card),
  plus `test_models.py` (valid and invalid examples).
  Owner C · Covers FR-1, 5, 13, 14, 27 · Verify: pytest
- [ ] **T5: Registry data.** `code/data/registry/*` (10 agent cards, capabilities catalogue incl. the `staffing_forecast`
  gap, mappings, permissions, tools, health) and `code/data/policy/policies.yaml`.
  Owner C (T may review) · Covers FR-41 · Verify: JSON/YAML parse + model validation in `test_dataset.py`
- [ ] **T6: Evidence generator + evidence files** `[hard]`. `code/tools/generate_dataset.py` (seeded) → CSVs, plus the
  hand-authored markdown (SLA policy, runbook, restricted treasury policy, noise/false leads, one planted prompt-injection line).
  Owner C/T · Covers FR-42 · Verify: running the generator twice gives byte-identical output
- [ ] **T7: Scenarios, runtime conditions, eval file, data dictionary.** `scenarios.json` (objective text only),
  `runtime_conditions.json`, `eval/expected_outcomes.json`, `code/data/DATA_DICTIONARY.md`.
  Owner C · Covers FR-41, 44 · Verify: files parse
- [ ] **T8: Dataset validator + isolation test.** `code/tools/validate_dataset.py` (foreign keys, permissions, scenario/eval
  consistency). `test_dataset.py` adds an AST scan asserting `code/src` never references `eval`.
  Owner C · Covers FR-43, 44, AC-19 · Verify: pytest + `python code/tools/validate_dataset.py`

## M3 · Marketplace core (target 23:00)
- [ ] **T9: SQLite storage + append-only audit log** `[hard]`. `storage/db.py` (schema, UPDATE/DELETE triggers) and
  `audit/log.py` (append, hash chain, verify, export). `test_audit.py` covers the chain, tamper detection and trigger blocking.
  Owner C · Covers FR-32–34, AC-14 (partial), E15 · Verify: pytest
- [ ] **T10: Registry store + validation + BM25 search.** `registry/store.py`, `validation.py`, `search.py`. Loads seed cards.
  `test_registry.py`. Owner C · Covers FR-1–5, 8, AC-1, E14 · Verify: pytest
- [ ] **T11: Policy enforcement point.** `policy/engine.py`: deny-by-default, `on_behalf_of` check, redaction option, audit
  of allow/deny. `test_policy.py`. Owner C · Covers FR-19, 20, AC-10 (unit), E5, E6 · Verify: pytest
- [ ] **T12: Evidence store + gated tools.** `evidence/store.py`: read-only access only via the PEP, with evidence IDs.
  Owner C · Covers FR-7, 21 · Verify: pytest (`test_policy.py` extended)
- [ ] **T13: Capability planner.** `planner/planner.py`: rules + BM25 with a rationale and dependencies, LLM hook
  (no-op in mock). `test_planner.py` checks S1–S3 produce different capability sets.
  Owner C · Covers FR-6, 7, AC-2 (partial), E1 · Verify: pytest
- [ ] **T14: Matching: eligibility, ranking, selector.** `matching/*`, with reason codes and score breakdown, standby list.
  `test_matching.py`. Owner C · Covers FR-9–12, AC-3, AC-4 · Verify: pytest
- [ ] **T15: Reputation.** `learning/reputation.py`: EWMA updates feeding ranking. `test_matching.py` adds the reputation
  rank-drop case. Owner C · Covers FR-36, AC-16 · Verify: pytest

## M4 · Swarm execution (target 02:00)
- [ ] **T16: LLM gateway + mock provider.** `llm/gateway.py`, `llm/providers/mock.py`, `llm/prompts.py`: budgets, redaction,
  audit, deterministic mock. `test_llm_gateway.py`. Owner C · Covers FR-37–39 · Verify: pytest
- [ ] **T17: Agent protocol + runtime.** `agents/base.py`, `agents/runtime.py`: timeouts, fault injection from
  `runtime_conditions.json`, schema validation of results. Owner C · Covers FR-13, 14, 22, E4, E16 · Verify: pytest
- [ ] **T18: Agent handlers (retrieval & analysis).** `ops-metrics-retriever`, `keyword-evidence-search`,
  `process-bottleneck-analyzer` (emits the `data_quality_validation` request on its trigger), `data-quality-agent`.
  Owner C · Covers FR-6, 16 · Verify: pytest (`test_agents.py`)
- [ ] **T19: Agent handlers (hypotheses, policy, classification).** `change-correlation-agent`, `release-impact-analyzer`
  (conflicting `claim_key`), `policy-controls-agent` (requests the restricted policy), `risk-taxonomy-agent`,
  `customer-account-lookup`. Owner C · Covers FR-6, 25 · Verify: pytest
- [ ] **T20: Task board + delegation broker + budget.** `swarm/board.py`, `broker.py`, `budget.py`.
  Owner C · Covers FR-15, 18, 20, 26 · Verify: pytest
- [ ] **T21: Swarm supervisor** `[hard]`. `swarm/supervisor.py`: state machine, rounds by dependency, retry → replace →
  gap, recruit/release, budget stop, dissolve, reputation update, full audit events. `test_supervisor.py`.
  Owner C · Covers FR-12–17, 22–26, 35, AC-5, AC-7, AC-15, AC-18 · Verify: pytest
- [ ] **T22: Challenge + consolidator + evidence-challenge agent** `[hard]`. `consolidation/challenge.py`, `consolidator.py`,
  `evidence-challenge-agent`. `test_consolidation.py`. Owner C · Covers FR-25, 27, 28, AC-9, AC-11, AC-12 · Verify: pytest
- [ ] **T23: Review service.** `review/service.py`: approve / reject / investigate (reopen, insight v+1), dissolved-swarm guard.
  `test_review.py`. Owner C · Covers FR-29–31, AC-13, E13 · Verify: pytest
- [ ] **T24: End-to-end scenario tests** `[hard]`. `test_scenarios.py`: S1–S3 in mock mode vs `eval/expected_outcomes.json`,
  under 60 s each, plus a prompt-injection test (`test_security.py`).
  Owner C · Covers AC-2, 6, 8, 9, 11, 12, 17, E12 · Verify: pytest

## M5 · API, UI, providers (target 03:30)
- [ ] **T25: API routes + SSE.** `api/routes.py` (registry, capabilities, scenarios, swarms, review, cancel, audit +
  verify, LLM mode, SSE events). Extends `test_api.py`. **The API contract is frozen after this task.**
  Owner C · Covers FR-4, 34, 38, 40 · Verify: pytest
- [ ] **T26: Web UI.** `ui/static/*`: submit, live swarm (candidates, reasons, tasks, board, events), insight, review
  buttons, audit view + integrity check, registry browser, LLM mode badge. `textContent` only.
  Owner T (Claude reviews) · Covers FR-40, AC-21 · Verify: manual walkthrough of S1–S3 in the browser, plus
  `curl -f localhost:8080/`
- [ ] **T27: Real LLM providers + replay.** `llm/providers/{anthropic,openai,gemini,ollama,replay}.py`,
  `code/tools/record_replay.py`, fallback to mock on error (E11). Tests use mocked httpx transports.
  Owner C · Covers FR-37, E11 · Verify: pytest. Manual live check only if a key is available

## M6 · Ship (target 05:30)
- [ ] **T28: Docker + self-check pass.** Rebuild, run the offline tests in the image, start with `.env.example`, run
  `bash .github/scripts/self-check.sh`. Owner C · Covers AC-20 · Verify: self-check output (no ❌)
- [ ] **T29: Architecture + Req 17/18 docs.** `artifacts/arch/architecture.md` (Mermaid + data flow, delete placeholder),
  `artifacts/docs/ai-models-prompts-safeguards.md`, `artifacts/docs/test-results.md` (from the pytest output + known
  limitations), `THIRD_PARTY_LICENSES.md`. Owner C · Covers Req 16–18, NFR-8 · Verify: files exist, self-check diagram ✅
- [ ] **T30: README.** Replace the template (all sections, how to run, modes, security). Remove the template-only sections.
  Owner C · Covers Req 15 · Verify: self-check README ✅
- [ ] **T31: Two-page summary + deck.** `artifacts/docs/two-page-summary.md`, `docs/CodeItOn_LT_Demo_UC09_Team45_2026.pptx`
  (copied from the template, placeholders filled, guidance slide deleted). Owner T · Covers Req 20 · Verify: manual
- [ ] **T32: Demo video + DEMO.md link.** Record S1–S3 (2–3 min, unlisted YouTube/Loom), add the link, delete the
  placeholder README in `artifacts/demo`. Owner T · Covers Req 19 · Verify: self-check demo link ✅
- [ ] **T33 (optional stretch): `deploy/docker-compose.yml`** production topology (internal network, gateway egress).
  Owner C · Verify: `docker compose -f deploy/docker-compose.yml config`

## Phase 5 · Final audit (target 05:30–05:45)
- [ ] Diff vs spec (AC table with evidence), full test suite, image tests offline, self-check, README checklist, **push by 05:45**.

## Ownership (D-007: solo mode)
**sourya-guha builds everything with Claude, one task at a time.** Every task is committed under sourya-guha's
identity. sourya-guha pushes; Claude never pushes. The `Owner C/T` labels above are historical only.
Order: T1 → T33 in sequence, then the Phase 5 audit.
