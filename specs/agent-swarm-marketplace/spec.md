# Spec: Agent Swarm Marketplace (UC09)

Status: **APPROVED 5 Dec 17:10** · Owner: Team T45 · Sources: problem statement PDF (Req 1–20),
`Challenge Overview.md`, participant guide. Decisions: `decisions.md` (D-001…D-003).

## 1. Problem statement & goal

**Problem.** Enterprises will run thousands of specialised AI agents. No central orchestrator can know
which agents exist, which one fits a task, or what expertise a problem will need as it unfolds. Static
workflows can't adapt.

**Goal.** Build a marketplace where agents publish what they can do, and where a submitted investigation
question causes a temporary swarm to form, investigate using only approved evidence, adapt when things go
wrong, produce an evidence-backed insight for a human reviewer, leave a complete audit trail, and dissolve.

**Demonstration domain.** Operational efficiency in a fictional bank's **payment operations**. Example
question: *"Wire straight-through-processing (STP) fell from 94% to 81% this week. Why, and what should we fix?"*
Each result is a **risk insight**: findings, evidence, confidence, contradictions, gaps, an operational-risk
classification and an optimisation recommendation.

**The product is the marketplace**, not any single agent and not a payments system.

## 2. Users
| Role | Needs |
|---|---|
| **Investigator** | Submits a question, watches the swarm work, reads the insight |
| **Human reviewer** | Approves, rejects or requests further investigation. Holds final authority |
| **Agent publisher** | Registers or updates an agent card. Sees why their agent was or wasn't picked |
| **Governance / audit** | Reconstructs exactly what happened and verifies the record wasn't altered |

## 3. Functional requirements

### Registry & capabilities (Req 1)
- **FR-1** Agents publish an **agent card**: id, version, name, description, capabilities offered, accepted input
  types, output schema, supported domains, required permissions, tools used, cost estimate, latency estimate,
  availability/health, known limitations, and a quality/reputation score.
- **FR-2** Cards are validated when published. Malformed cards, or cards that reference unknown capabilities or
  permissions, are rejected with a clear reason.
- **FR-3** Cards can be updated (new version), marked unavailable or deprecated. Health status can change at runtime.
- **FR-4** The registry can be browsed and searched by capability, domain, free text and status.
- **FR-5** There is a capability catalogue: each capability has an id, a plain-language description, a category
  and tags, independent of any agent name.

### Objective intake & capability planning (Req 2)
- **FR-6** An investigator submits an objective: question text, optional scope (date range, business process)
  and priority.
- **FR-7** The marketplace determines the required capabilities for the objective and records the rationale
  for each. This works without an LLM (rule/keyword based) and better with one.

### Discovery & selection (Req 3, 4)
- **FR-8** For each required capability, the marketplace finds candidate agents from the registry using their
  structured descriptions. Agent lists are never hardcoded per scenario.
- **FR-9** Hard eligibility filters: the agent has the permissions the task needs and is authorised for them,
  accepts the input type, covers the domain, and is available. An ineligible agent is excluded, with the
  specific failed rule recorded.
- **FR-10** Eligible agents are ranked by capability fit, health, cost, latency and reputation. The score
  breakdown is recorded.
- **FR-11** Every candidate's outcome (selected / rejected / standby) and the reason is recorded and visible.
- **FR-12** A temporary swarm is formed. Different objectives produce different swarm compositions.

### Delegation & collaboration (Req 5)
- **FR-13** Each delegated task carries a contract: objective, relevant context, permitted tools and evidence,
  expected output schema, limits (deadline, steps, cost), and completion/failure states.
- **FR-14** Agents report status: `pending → running → succeeded | failed | timed_out | cancelled`.
- **FR-15** Agents exchange results through a shared **task board** that swarm members can read. Each result
  cites evidence IDs.
- **FR-16** During execution an agent can request a capability the swarm lacks. The marketplace discovers,
  vets and **recruits** a new agent mid-run, or reports a gap.
- **FR-17** Agents that are no longer needed are **released** from the swarm mid-run, with a reason.
- **FR-18** An agent can ask the marketplace to have another agent perform a task for it (brokered delegation).
  It never calls another agent's data source directly.

### Evidence & tool boundaries (Req 7)
- **FR-19** All evidence and tool access goes through one policy-enforcement point that checks the
  **requesting** agent's permissions.
- **FR-20** Brokered requests are checked against the original requester's permissions, so restricted data
  can't be obtained through another agent (no confused deputy). A denial returns a refusal, or a redacted
  summary if policy allows one, and is logged.
- **FR-21** Evidence content is treated as untrusted data. Instructions embedded in evidence are never executed.

### Adaptation & failure handling (Req 9)
- **FR-22** A transient failure or timeout is retried once on the same agent.
- **FR-23** If the retry fails, the agent is **replaced** by the next-best eligible agent, and the replacement is recorded.
- **FR-24** If no eligible agent exists for a capability, a **capability gap** is recorded and surfaced in the
  insight and to the reviewer. The swarm never fabricates output for a missing capability.
- **FR-25** Conflicting agent outputs are both preserved, flagged as a contradiction with both evidence trails,
  and left for the reviewer to resolve. They are not silently averaged.
- **FR-26** Each swarm has a **budget** (max rounds, retries per task, deadline, LLM token/call cap). When the
  budget runs out, the swarm stops gracefully and returns a partial insight marked incomplete.

### Consolidation & challenge (Req 8)
- **FR-27** Outputs are consolidated into a **risk insight**: summary; findings, each citing evidence IDs;
  confidence per finding and overall; contradictions; unsupported claims; evidence gaps; unresolved
  questions; operational-risk category; optimisation recommendation(s).
- **FR-28** An evidence-challenge step checks that every cited evidence ID exists and is relevant. Claims that
  fail are marked **unsupported**, not removed.

### Human review (Req 10)
- **FR-29** Every insight goes to a reviewer queue. The reviewer can **approve**, **reject** or **request
  further investigation**, with a required comment for the last two.
- **FR-30** "Request further investigation" reopens the same swarm (or a recomposed one) with the reviewer's
  question added, and produces a new insight version.
- **FR-31** No insight is final, and no recommendation is actionable, without a reviewer decision.

### Audit trail (Req 11)
- **FR-32** An append-only runtime audit log records: objective submitted, capabilities planned, candidates
  considered with selection/rejection reasons, swarm formed, tasks delegated, status changes, tool and evidence
  access (allowed and denied), results, recruitments, releases, retries, replacements, gaps, conflicts, budget
  events, the insight, reviewer actions and dissolution.
- **FR-33** Each audit record is hash-chained to the previous one. The integrity of a swarm's chain can be
  verified, and a tampered record is detected.
- **FR-34** A swarm's audit trail can be viewed and exported as JSON.

### Dissolution (Req 12)
- **FR-35** A swarm dissolves when the reviewer approves or rejects, or when it is terminated (budget exhausted
  or cancelled by a user). All agents are released, the dissolution is recorded, and the swarm accepts no
  further tasks.

### Learning (PDF: "evaluate, and learn from one another")
- **FR-36** Agent reputation is updated from run outcomes: success, failure, timeout, claims flagged as
  unsupported, and reviewer approval or rejection. The updated reputation affects future ranking (FR-10).

### AI models & modes
- **FR-37** All model calls go through one LLM gateway. Providers are configurable:
  `mock` (default, deterministic, offline), `replay`, `anthropic`, `openai`, `gemini`, `ollama`.
- **FR-38** The active mode is always shown in the UI and recorded in the audit trail.
- **FR-39** The app is fully functional in `mock` mode with no API key and no internet.

### User interface
- **FR-40** A web UI for: submitting an objective; watching the swarm live (planned capabilities, candidates
  with selected/rejected reasons, tasks and statuses, task board, recruit/release/replace events); reading the
  insight; reviewer actions; the audit-trail view with an integrity check; and the registry browser.

### Synthetic data (Req 13, Challenge Overview §3–4)
- **FR-41** The team generates the synthetic dataset from the organisers' prompt. It covers agents,
  capabilities, agent-capability mappings, permissions, tools/evidence sources, availability/health, domain
  evidence, scenarios, and **eval-only** expected outcomes, each with a data dictionary.
- **FR-42** The domain evidence includes: evidence supporting more than one hypothesis, irrelevant noise and
  false leads, missing evidence, at least one contradiction, at least one restricted resource, and at least one
  condition that appears only during execution.
- **FR-43** A validation step checks referential integrity: foreign keys, permissions, and consistency between
  scenario conditions and expected outcomes.
- **FR-44** The eval-only expected outcomes are never read by the planning, selection or reasoning components.

### Operations
- **FR-45** `GET /health` reports service status. The app runs in a single container, listening on 0.0.0.0:8080.
- **FR-46** All configuration comes from environment variables, and `.env.example` documents every one.

## 4. Scenarios (behaviour to demonstrate)
Expected outcomes are **not** listed here. They live only in the eval-only file (FR-44).
- **S1 Different expertise:** STP-rate drop. Needs metrics retrieval, change correlation, risk taxonomy and evidence challenge.
- **S2 Changing need:** reconciliation-break spike. The first evidence points to one counterparty file format, so
  a data-quality capability is recruited mid-run and the no-longer-needed agent is released.
- **S3 Exception/boundary:** SLA-breach investigation. One agent times out and is replaced, two agents
  disagree on the root cause, a restricted policy request is denied, and a staffing-forecast capability is
  missing (gap).

## 5. Non-functional requirements
- **NFR-1 Offline:** the tests and the app run with `--network=none`.
- **NFR-2 Security:** least privilege; no secrets in git, logs or the UI; LLM outputs schema-validated;
  mitigations for the OWASP LLM Top 10 documented.
- **NFR-3 Performance:** each scenario completes in under 60 s in `mock` mode on a laptop.
- **NFR-4 Extensibility:** registry, evidence store, policy engine, LLM provider and audit sink sit behind
  interfaces. A new agent is added by publishing a card plus a handler, with no change to the marketplace core.
- **NFR-5 Interoperability:** agent cards follow the A2A Agent Card format.
- **NFR-6 Observability:** a trace ID flows from objective → swarm → task → tool call → audit record. Logs are structured JSON.
- **NFR-7 Data:** synthetic only. No PII, production data or credentials.
- **NFR-8 Licensing:** open-source dependencies with their licenses listed.

## 6. Edge cases & failure modes
| # | Case | Expected handling |
|---|---|---|
| E1 | Objective matches no known capability | Insight says "cannot investigate". Gap recorded. Routed to reviewer |
| E2 | Every candidate for a capability is ineligible | Gap with each rejection reason (FR-24) |
| E3 | Agent times out, and the retry times out too | Replaced by next-best (FR-23). Gap if there is none |
| E4 | Agent returns output that fails schema validation | Treated as a failure → retry/replace. Raw output kept in audit |
| E5 | Agent requests restricted evidence directly | Denied, logged, task continues without it. Gap noted |
| E6 | Agent requests restricted evidence via another agent | Denied against the original requester (FR-20) |
| E7 | Two agents produce contradictory findings | Both kept and flagged (FR-25). Confidence lowered |
| E8 | Claim cites a non-existent or irrelevant evidence ID | Marked unsupported (FR-28) |
| E9 | Budget exhausted mid-run | Graceful stop. Partial insight marked incomplete (FR-26) |
| E10 | Mid-run recruit finds no eligible agent | Gap recorded. Swarm continues |
| E11 | LLM provider unreachable or key missing | Falls back to `mock` with a visible notice and an audit record |
| E12 | Evidence contains injected instructions | Ignored as data (FR-21) |
| E13 | Reviewer acts on an already-dissolved swarm | Rejected with a clear message |
| E14 | Malformed or duplicate agent card | Rejected at publish (FR-2) |
| E15 | Audit record altered after the fact | Integrity check fails and identifies the record (FR-33) |
| E16 | Health status changes to unavailable mid-run | Agent treated as failed → replaced |

## 7. Acceptance criteria
Each criterion must be verifiable by an automated test unless marked *(manual)*.
- **AC-1** Publishing a valid card makes the agent discoverable. A malformed card is rejected with a reason. *(FR-1–5, E14)*
- **AC-2** For S1, S2 and S3, the planned capabilities each include a rationale, and the three swarms differ in composition. *(FR-6–8, FR-12)*
- **AC-3** The PII-requiring agent is never selected, and its rejection reason names the failed permission rule. *(FR-9, FR-11)*
- **AC-4** Every candidate for every capability has a recorded outcome and reason, and the selected agent's score breakdown is recorded. *(FR-10, FR-11)*
- **AC-5** Each delegated task has a complete contract and goes through valid status transitions only. *(FR-13, FR-14)*
- **AC-6** In S2, a new agent is recruited after the triggering evidence appears, and an agent is released, both with reasons in the audit trail. *(FR-16, FR-17)*
- **AC-7** In S3, the timed-out agent is retried once and then replaced by the next-best agent. *(FR-22, FR-23)*
- **AC-8** In S3, the staffing-forecast need produces a recorded capability gap and no fabricated output. *(FR-24)*
- **AC-9** In S3, the conflicting root-cause findings both appear in the insight's contradictions. *(FR-25)*
- **AC-10** Direct and brokered requests for the restricted policy are both denied and logged. *(FR-19, FR-20, E5, E6)*
- **AC-11** Every finding in every insight cites at least one existing evidence ID. Planted bad citations are flagged unsupported. *(FR-27, FR-28)*
- **AC-12** The insight contains every FR-27 section, including confidence and the optimisation recommendation. *(FR-27)*
- **AC-13** Approve, reject and request-further-investigation each work. The last produces a new insight version. No insight is final without a decision. *(FR-29–31)*
- **AC-14** The audit trail contains every FR-32 event type for a full run. Chain verification passes, and fails after a record is altered. *(FR-32–34, E15)*
- **AC-15** After a reviewer decision or a termination, the swarm is dissolved and further tasks are refused. *(FR-35, E13)*
- **AC-16** After a run in which an agent failed, that agent's reputation is lower, and its rank drops in an otherwise identical selection. *(FR-36)*
- **AC-17** With no API key and no network, all three scenarios complete in `mock` mode in under 60 s each, and the mode is visible. *(FR-37–39, NFR-1, NFR-3)*
- **AC-18** A swarm whose budget is set below what it needs stops gracefully with a partial insight marked incomplete. *(FR-26, E9)*
- **AC-19** The dataset validator passes, and no marketplace module imports or reads the eval-only file. *(FR-41–44)*
- **AC-20** `docker build` succeeds from a fresh clone. The tests pass inside the image with `--network=none`. `GET /health` returns 200 on 0.0.0.0:8080. *(FR-45, FR-46)*
- **AC-21** *(manual)* The UI shows a full scenario run end to end: live swarm, insight, review actions, and the audit view with the integrity check. *(FR-40)*
- **AC-22** *(manual)* The repo contains the README, architecture diagram, model/prompt/safeguard description, scenario test results with known limitations, two-page summary, license list, deck and demo link. *(Req 14–20)*

## 8. Non-goals
- A real or simulated payments engine, or any processing of payments.
- Production data, real customer data, real credentials, or connections to real bank systems.
- Autonomous final decisions or automatic remediation actions.
- User accounts, login or SSO. Reviewer identity is a free-text name; real authn/z is a documented next step.
- One container per agent or Kubernetes in the graded build. A Compose file showing the production topology is optional.
- Fine-tuning or training models. Hosted embedding models in the default path.
- Supporting 10,000 agents in the prototype. We show the design scales (interfaces, indexed search) and test with about 8–15 agents.
- Editing organiser files under `docs/`.

## 9. Assumptions
- The defaults in D-002 apply. The live LLM provider is chosen once the team confirms which key it has.
- Times and the deadline are IST. The hard freeze is 06:00 on 6 Dec.
