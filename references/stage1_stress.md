# Stage 1: Cold-Start Adversarial Stress Test (`/proto-stress`)

Performs an adversarial pre-mortem on a raw scientific or engineering problem
BEFORE any experimental recipe, architecture, or solution is proposed. Produces
`<run_dir>/01_risk_ledger.md` for Gate 1 review.

## 1. Anti-Anchoring Redline (Non-Negotiable)

- **FORBIDDEN in Stage 1**: Never draft step-by-step experimental recipes,
  reagent concentrations, parameter guesses, or "recommended solution" sections.
- **REQUIRED in Stage 1**: Interrogate hidden premises, identify confounding
  variables and measurement artifacts, enumerate failure modes (FMEA), and list
  sharp falsification questions that Stage 2 must answer.

## 2. Pre-Flight Setup

1. Confirm `<run_dir>` (a dedicated protocol folder or conversation scratch
   directory; NEVER write `.agents/` or `GEMINI.md` into user workspaces).
2. Initialize `<run_dir>` via [gate_guard.py](../scripts/gate_guard.py):
   ```bash
   python3 <plugin_root>/scripts/gate_guard.py init --run-dir <run_dir>
   ```
3. Ensure `<run_dir>/00_problem_seed.md` exists and contains ONLY:
   - Neutral scientific/engineering objective and scope boundaries;
   - Verified local fact file paths (raw data, datasheets, prior lab notes);
   - Zero solution proposals or draft SOPs.
4. Review the 5 mandatory ledger headings in
   [01_risk_ledger_template.md](./01_risk_ledger_template.md).

## 3. Primary Execution: Cold-Start `run_workflow` (Preferred)

Invoke [wf_stage1_stress.py](../scripts/wf_stage1_stress.py) using
`run_workflow` to guarantee structural cold-start isolation across three
independent red-team lenses:

```text
run_workflow(
  ScriptPath="<plugin_root>/scripts/wf_stage1_stress.py",
  Args={
    "run_dir": "<run_dir>",
    "seed_path": "<run_dir>/00_problem_seed.md",
    "fact_paths": ["<optional_verified_local_fact_paths>"]
  },
  Description="Stage 1 cold-start 3-lens adversarial risk ledger"
)
```

What [wf_stage1_stress.py](../scripts/wf_stage1_stress.py) executes:
1. Fans out 3 cold-start `type_name="research"` red-team agents via `parallel()`
   with per-branch `try/except` isolation:
   - **Mechanistic & Premise Skeptic** (invalid assumptions, theoretical gaps)
   - **Experimental Artifact & Confounder Hunter** (drift, crosstalk, false positives, dual-artifact traps)
   - **Feasibility & FMEA Analyst** (equipment limits, yield/cost bottlenecks, safety redlines)
2. Runs a single cold-start synthesizer emitting strict JSON and writes
   `<run_dir>/01_risk_ledger.md` matching
   [01_risk_ledger_template.md](./01_risk_ledger_template.md).

## 4. Fallback Execution (If `run_workflow` Is Unavailable)

Spawn a fresh read-only `research` subagent (zero parent chat history) given
ONLY `<run_dir>/00_problem_seed.md`, explicit `fact_paths`, and
[01_risk_ledger_template.md](./01_risk_ledger_template.md).
Instruct it to populate all 5 mandatory headings across the three red-team
lenses without proposing any experimental steps, and save the output to
`<run_dir>/01_risk_ledger.md`.

## 5. Gate 1 Mechanical Audit

Run the Stage 1 deterministic audit:
```bash
python3 <plugin_root>/scripts/gate_guard.py audit-stage --run-dir <run_dir> --stage 1 --json
```
Verify:
- Exit code 0 and all 5 mandatory headings from
  [01_risk_ledger_template.md](./01_risk_ledger_template.md) are present;
- Zero premature-anchoring warnings (strip any accidental recipe/SOP prose if
  flagged and re-run `audit-stage --stage 1 --json`).

## 6. Gate 1 Handoff & Human Checkpoint Cue

Summarize the top `CRITICAL` failure modes and open falsification questions from
`<run_dir>/01_risk_ledger.md` and ask the user to approve advancing to Stage 2
([proto-grill](./stage2_grill.md)).

Always print this checkpoint cue (NEVER execute UI slash commands as a tool):

> **Human Checkpoint Cue (Optional UI Action):** Review `<run_dir>/01_risk_ledger.md`.
> If context is large, type `/compact` in chat and start Stage 2 (`/proto-grill`)
> attaching `@<run_dir>/01_risk_ledger.md` and `@<run_dir>/00_problem_seed.md`.
