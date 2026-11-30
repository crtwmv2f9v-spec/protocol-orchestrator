# Stage 2: Boundary Interrogation & Contract Lock (`/proto-grill`)

Converts the Stage 1 risk ledger into an unambiguous, immutable 4-table
Boundary Contract (`02_boundary_contract.md`) and locks its SHA-256 digest
(`.contract.sha256`) at Gate 2 before any protocol architecture begins.

## 1. Pre-Flight Context

1. Read `<run_dir>/00_problem_seed.md` and `<run_dir>/01_risk_ledger.md`.
2. If re-entering Stage 2 after a Stage 5 `REJECT` escalation
   (`escalate_to_stage_2: true`), also read `<run_dir>/05_judge_verdict.md` to
   identify which boundary constraint proved infeasible or contradictory.
3. Read [02_boundary_contract_template.md](./02_boundary_contract_template.md)
   so every table heading and blacklist token matches the deterministic parser in
   [gate_guard.py](../scripts/gate_guard.py).
4. Keep all artifacts inside `<run_dir>`; NEVER write `.agents/` or `GEMINI.md`
   into user workspaces.

## 2. Structured Interrogation Rules (Anti-Anchoring)

Drive 1–3 concise, high-signal interview rounds with the user:
- Use `ask_question` for discrete architectural trade-offs, always presenting
  **orthogonal options with explicit pros/cons** rather than nudging toward one
  preset recipe.
- Ask direct plain-text questions for concrete lab/engineering limits: exact
  instrument ranges, material inventory, sample count caps, time/budget bounds,
  biosafety/chemical constraints, and required deliverable formats.
- Map every top failure mode in `01_risk_ledger.md` to at least one of:
  1. A **Hard Constraint** (Table 1);
  2. A **Control or Anti-Artifact Redline** (Table 2);
  3. A **Quantitative Acceptance Criterion** (Table 3); or
  4. An explicit **Do-Not-Do Blacklist** prohibition (Table 4).
- Never invent instrument limits or literature baselines; record verified user
  facts verbatim and defer unverified parameters to Stage 3 evidence tags.

## 3. Drafting `02_boundary_contract.md`

Write `<run_dir>/02_boundary_contract.md` following
[02_boundary_contract_template.md](./02_boundary_contract_template.md)
with all 4 mandatory tables:

1. **Table 1 — Hard Constraints**: Non-negotiable physical, instrumentation,
   scope, format, and resource limits.
2. **Table 2 — Controls & Anti-Artifact Redlines**: Mandatory negative/positive
   controls, blinding/randomization, calibration checks, and artifact guards.
3. **Table 3 — Quantitative Acceptance Criteria (Go/No-Go)**: Binary,
   measurable pass/fail thresholds (zero vague words like "good" or "improved").
4. **Table 4 — Do-Not-Do Blacklist**: Explicit `DO-NOT-*` negative constraints
   plus machine-scannable `` `BLACKLIST: <term>` `` tokens for prohibited
   reagents, methods, tools, or anti-patterns that `gate_guard.py` will scan for
   in Stage 4.

Present the full draft to the user and require explicit approval before locking.

## 4. Gate 2 Cryptographic Lock & Verification

After the user explicitly approves `02_boundary_contract.md`, run
[gate_guard.py](../scripts/gate_guard.py):

```bash
python3 <plugin_root>/scripts/gate_guard.py lock-contract --run-dir <run_dir> --max-veto 2
python3 <plugin_root>/scripts/gate_guard.py audit-stage --run-dir <run_dir> --stage 2 --json
```

Confirm:
- `lock-contract` exits 0, records extracted `DO-NOT` / `BLACKLIST:` rules, and
  writes `<run_dir>/.contract.sha256` (`veto_round: 0`, `max_veto_cycles: 2`).
- `audit-stage --stage 2 --json` exits 0 (`verify-lock` verified).
- **Immutability Rule**: Once locked, NEVER edit `02_boundary_contract.md` in
  Stages 3–5. Any change requires explicit user authorization and a fresh
  `lock-contract` run.

## 5. Gate 2 Mandatory Human Checkpoint Cue

Stop here to enforce context hygiene before Stage 3 ([proto-plan](./stage3_plan.md)).
NEVER attempt to execute chat UI slash commands programmatically; print this
exact cue for the user:

> **Human Checkpoint Cue (Required UI Action):** Gate 2 is SHA-256 locked
> (`<run_dir>/.contract.sha256`). Type `/compact` in chat now to flush Stage 1–2
> debate history, then start Stage 3 (`/proto-plan`) attaching
> `@<run_dir>/02_boundary_contract.md` and `@<run_dir>/01_risk_ledger.md`.
