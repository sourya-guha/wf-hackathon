# Workflow: Spec-Driven Development (SDD)

This is the working agreement Claude follows in this repo. `CLAUDE.md` points here, so it
still applies after `/compact` or in a new session. If this file and a chat message conflict,
the latest explicit instruction from the user wins. Claude then updates this file to match.

## Project context (fixed)

- **Event:** CodeItOn 2026 hackathon. Team T45, use case **UC09: Agent Swarm Marketplace (Digital Workforce)**.
- **Source of truth for requirements:** `docs/Use case/UC09_AgentSwarm_Problem_Statement.pdf`, `docs/Data and FAQs/Challenge Overview.md` (includes the data-generation prompt; **we generate the synthetic dataset ourselves**), and the participant guide in `README.md` (Docker is required). Organiser files in `docs/` are **read-only**: never edit, move or rename them.
- **Timeline:** hackathon runs **Sat 5 Dec 16:00 → Sun 6 Dec 06:00** (about 14 h). The repo goes read-only at **06:00 freeze**. Everything has to be pushed before then.
- **Evaluation constraints. These apply to every phase and are non-negotiable:**
  1. A real `Dockerfile` at the repo root (or `code/`) that builds from a fresh clone. Every file it copies must be committed.
  2. The app listens on `0.0.0.0` on the `EXPOSE`d port and serves `GET /health`.
  3. Tests live under `code/test/`, the test tool is installed in the image, and the tests pass **with no internet**.
     LLM and external calls are mocked.
  4. The app starts with only the values in `.env.example`. No secrets are committed.
  5. Expected scenario outcomes live in an evaluation-only file, kept apart from the selection and reasoning code.
  6. Artifacts: a real `README.md`, a diagram in `artifacts/arch/`, a demo link in `artifacts/demo/DEMO.md`, and the deck in `docs/`.
  7. Brief deliverables: models/prompts/rules/safeguards description (#17), scenario test results with known limitations (#18), two-page summary covering business value, risks and next steps (#20), dependency and license list.
  8. The grader builds and runs **one image** from the root `Dockerfile`, so the whole app must run in that single container. Docker Compose is optional and only for showing the production topology.
- **Self-check:** `bash .github/scripts/self-check.sh` (needs Docker), or Actions → *Submission self-check*.

## Ground rules

1. **No skipping phases.** One phase at a time. At the end of each phase Claude stops and asks
   **"Approve to proceed?"** No application code is written before Phases 1–3 are approved.
2. **File-backed memory.** All decisions live under `specs/<feature-name>/` (repo-relative, not `/specs`):
   `spec.md`, `plan.md`, `tasks.md`, `decisions.md`. Chat is not the record.
3. **Reuse over invention.** Before proposing code, Claude reads the existing code (read-only) and reuses
   its helpers, patterns and conventions.
4. **Learn from corrections.** When the user corrects a convention, command or architectural choice,
   Claude adds a one-line rule to `CLAUDE.md` right away, under "Rules learned".
5. **Change control.** If implementation shows that the spec or plan is wrong, Claude stops, proposes the
   amendment, records it in `decisions.md`, and gets approval before continuing. No silent scope drift.
6. **Questions are bounded.** At most 5 clarifying questions per phase. Each one carries a recommended default,
   so "go with defaults" is always a valid answer.
7. **Honest reporting.** Real command output only. A failing or skipped test is reported as failing or skipped.
8. **Git.** Claude never commits `.env` or secrets. Solo mode (D-007): commit each verified task locally on `main`; **Claude never pushes**, sourya-guha does.
9. **Work log (project audit trail).** `WORKLOG.md` at the repo root is an append-only record of the team's work.
   Each phase gate, task, decision and approval adds one entry: time (IST), who (person or Claude), phase/task id,
   what changed (files), commands run and their result (pass/fail), and the approval received. Entries are never
   edited or deleted. A mistake is corrected with a new entry. This is separate from the **application's**
   audit trail (Req 11), which records what the agents do at runtime.

## Engineering standards (enterprise-grade)

This workflow is written so that real engineers could adopt the result inside a regulated enterprise.
Every spec, plan and task is checked against the standards below. The prototype *aligns with* these
frameworks. It does not claim certification.

### Security
- **Threat model before code.** `plan.md` contains a STRIDE threat model. It also maps each risk in the
  **OWASP Top 10 for LLM Applications** to a mitigation: prompt injection, sensitive information disclosure,
  excessive agency, insecure output handling, unbounded consumption.
- **Least privilege by default.** Agents have no access unless granted. Every data or tool access goes
  through one policy-enforcement point, checked against the *requesting* agent's permissions. Agent B never
  fetches restricted data on behalf of agent A (no confused-deputy leaks). Denials are logged.
- **Policy as code.** Authorization rules are declarative data (YAML/JSON), not `if` statements scattered
  through agents. They are versioned and unit-tested.
- **Untrusted content stays untrusted.** Evidence text and agent outputs are data, never instructions.
  LLM outputs are schema-validated (Pydantic) before anything acts on them.
- **Secrets.** These come only from the environment. `.env` is never committed, and `.env.example` holds
  names and dummy values only. Secrets never appear in logs, the audit trail or the UI.
- **Network.** Agents get no internet access. All model traffic goes through one logged LLM gateway with
  per-swarm token and call budgets.
- **Supply chain.** Pin dependency versions, prefer open-source components, and record every dependency
  and its license in `docs/` or the README (this is a requirement in the brief). Use a small base image and
  run as a non-root user.

### Compliance & risk
- **Synthetic data only**: no PII, production data or credentials. The data generator documents this.
- **Human-in-the-loop.** Agents recommend. Only a human reviewer approves, rejects or requests more
  investigation. No autonomous final decisions.
- **Auditability.** The audit log is append-only and tamper-evident (each record hash-chained to the
  previous one). It covers discovery, selection and rejection reasons, delegation, tool use, evidence,
  conflicts, reviewer actions and dissolution.
- **Explainability.** Every claim cites evidence IDs that exist. Confidence, contradictions and open
  questions are stated explicitly.
- **AI governance.** Model, prompt, rule and safeguard choices are documented. This maps to the
  NIST AI RMF (Govern / Map / Measure / Manage) at a summary level.

### Scalability & extensibility
- **Interfaces at the seams.** Registry, evidence store, policy engine, LLM provider and audit sink each sit
  behind an interface, so SQLite → Postgres or in-process → message bus is a swap, not a rewrite.
- **Standards-based discovery.** Agent cards are modelled on the **A2A Agent Card** format, and tools are
  described the way **MCP** describes them, so external agents and tools can plug in later.
- **Stateless API.** All swarm state lives in the store, so the API scales horizontally.
- **Bounded execution.** Every swarm has a budget (rounds, retries, deadline, tokens/cost) that the
  supervisor enforces.
- **Observability.** A correlation/trace ID flows from objective → swarm → task → tool call → audit record,
  with structured JSON logs.

### Quality
- **Tests run offline.** LLM calls are mocked or replayed. The tests cover the scenarios, the policy
  rules and the failure paths, not just the happy path.
- **Deterministic default mode.** The container starts and demos with no API key at all.

## Phases

### Phase 0: Alignment
1. Read `CLAUDE.md`, this file, `USE_CASE.md`, the problem statement PDF, `docs/Data and FAQs/`, and the existing code.
2. Create or update `CLAUDE.md` with the tech stack, directory layout, build/test/run commands, conventions,
   and a pointer to this file.
3. Ask up to 5 clarifying questions, each with a recommended default.
4. **STOP.** Wait for answers and approval.

### Phase 1: Specification → `specs/<feature>/spec.md`
- Problem statement and goal
- Functional requirements, numbered `FR-1…`, in plain language with no implementation detail
- Edge cases and failure modes. For UC09 this must include missing capability, agent failure,
  conflicting results, unauthorized resource, and a condition that only appears during execution.
- Acceptance criteria, numbered `AC-1…`. Each one is testable and maps to one or more FRs.
- Non-goals: what we will not build or touch
- **STOP.** Ask for review and approval.

### Phase 2: Technical design → `specs/<feature>/plan.md`
- Architecture and data flow, with a Mermaid diagram that we reuse for `artifacts/arch/`
- Exact files to create or modify
- Existing code and utilities to reuse
- How each evaluation constraint (1–6 above) is met
- Testing and verification strategy: which test covers which `AC-n`, and how LLM calls are mocked
- **STOP.** Ask for review and approval.

### Phase 3: Task breakdown → `specs/<feature>/tasks.md`
- A numbered checklist (`- [ ] T1: …`), ordered by dependency. Each task is small, self-contained and independently verifiable.
- Each task lists **Files**, **Covers** (`FR`/`AC` ids) and **Verify** (the exact command).
  Tasks that need the stronger model are tagged **[hard]** (see "Model & effort per phase").
- The order puts a runnable skeleton first: Dockerfile + `/health` + one passing offline test.
  That way the repo is always submittable.
- Tasks are grouped into milestones (M1 skeleton, M2 core, M3 scenarios, M4 artifacts).
- **STOP.** Ask for approval.

### Phase 4: Implementation, one task at a time
For each task:
1. Name the task and the files it will touch.
2. Write or extend the test first where it makes sense, then implement **only** that task.
3. Run the task's **Verify** command, plus the full test suite if shared code changed.
4. Mark the task `[x]` in `tasks.md` and report a concise diff summary and the real test output.
5. **STOP** and ask for approval before the next task.

**Approval cadence:** the default is one task per approval. The user can say "batch to end of M2" or
"auto-continue". Claude then runs through to that milestone without stopping, unless a test fails or a
spec change is needed.

### Team session protocol (Phase 4): **SUSPENDED by D-007 (solo mode)**
> Not in use: sourya-guha builds alone. In solo mode Claude does one task per approval, commits each verified task
> locally as sourya-guha, and **never pushes**: sourya-guha pushes. Kept for reference if teammates rejoin.

Claude implements all code. Each teammate runs their own Claude Code session so that **their** commits carry
**their** git identity (each member's contribution is visible to the judges). Assignments are in `tasks.md`
→ "Team assignment".

**Trigger.** When a message identifies a team member, for example "I'm Jamianvesh", "this is avaniagarwalaa-sketch",
or just a handle or a name the member uses, Claude runs these steps:
1. **Identify.** Match the name to a row of the Team assignment table. Accept a GitHub handle or a first name
   the member gives. If the name matches nobody, or more than one row, ask; don't guess.
2. **Check identity.** Run `git config user.name` and `git config user.email`. If they don't belong to this member,
   **stop** and ask the member to set their own (`! git config user.name "…"` and `! git config user.email "…"`,
   using the email linked to their GitHub account so the commits count for them). Claude never forges another
   person's identity, and never commits as a member who isn't the one running the session.
3. **Sync.** `git pull --rebase origin main`. Read `tasks.md` and `WORKLOG.md`.
4. **Pick the task.** Choose the member's lowest-numbered unchecked task whose dependencies are checked `[x]`
   **and pushed**. If it's blocked, say who and which task it's waiting on, and offer the member's next unblocked
   task if there is one. Announce: "Starting T*n* for *member*: files …".
5. **Implement** per Phase 4 steps 1–4 above: only that task, tests first, real verify output.
6. **Commit locally** under the member's identity. One commit per task, message
   `T<n>: <summary>`, ending with the Claude co-author trailer (AI use is disclosed, as Req 17 asks). Add the
   member's `WORKLOG.md` row (Who = their handle) in the same commit.
7. **Ask before every push.** Never push without an explicit yes in this session. Before asking, show the
   commits to be pushed (`git log origin/main..HEAD --oneline`) and the files changed, then ask:
   **"Push T*n* now? (coordinate with the team first)"**. On yes: `git pull --rebase origin main` → re-run the
   tests if anything new came in → `git push origin main`. If a rebase conflict appears, stop and show it.
   Never force-push.
8. **Continue?** After the push (or if the member says hold), ask whether to start their next task.

**Git conventions for team mode** (replaces rule 8 where they differ): work on `main` with
`pull --rebase` (pushes are coordinated one at a time, so no long-lived branches). Commit after every verified
task. Push only on an explicit yes. Never commit `.env` or secrets.

### Phase 5: Final audit
1. Review the full `git diff main...HEAD` against `spec.md`: every `AC-n` is met (with evidence) and no non-goal is violated.
2. Run the full test suite and `docker build`, then run the tests inside the image with `--network=none`.
3. Run `bash .github/scripts/self-check.sh` if Docker is available.
4. Walk the README submission checklist and delete the template-only sections and placeholder READMEs.
5. Report the results: AC table (met / not met plus evidence), test output, self-check output, and any open risks.

## Model & effort per phase

Claude cannot switch its own model. The user switches it (`/model`). At each phase boundary,
Claude reminds the user which setting this table recommends for the next phase.

| Phase | Recommended setting | Why |
|---|---|---|
| 0 Alignment, 1 Spec, 2 Plan | Most capable model (Opus/Fable), high effort, **plan mode** (Shift+Tab) | Mistakes here are the most expensive ones. Plan mode keeps the work read-only. |
| 3 Tasks | Most capable model, normal effort | Ordering and dependencies need judgment, but the scope is small |
| 4 Implementation (routine tasks) | Sonnet, normal effort; `/fast` if time is short | Well-specified tasks don't need the top model. This saves time and usage. |
| 4 Hard tasks (orchestration logic, tricky bugs) | Switch back to the most capable model and high effort | Claude flags these tasks in `tasks.md` with **[hard]** |
| 5 Final audit | Most capable model, high effort; optionally `/code-review` | A last pass for correctness |

**Escalation rules**
- If a task fails verification twice, Claude stops and suggests moving up a model or effort level, rather than retrying blindly.
- **Max effort** and **`/code-review ultra`** (a multi-agent cloud review, billed, started only by the user)
  are used only when the user explicitly asks for them. Claude may *suggest* them for the final audit,
  but never starts them itself.

## Time-box guidance (hackathon)
If the clock is tight, the user may approve a phase with "good enough". Claude then keeps the
documents short rather than skipping them. A one-page spec is still a spec.
