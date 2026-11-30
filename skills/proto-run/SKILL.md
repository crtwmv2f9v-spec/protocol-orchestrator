---
name: proto-run
description: >-
  Activate ONLY when the user explicitly invokes `/proto-run` (with optional `stage={run|stress|grill|plan|swarm|judge}` or `/proto-*` alias) for the 5-stage scientific/engineering protocol state machine.
  Do NOT auto-trigger on routine coding, `/labnote`, `/oect-keithley`, `/cite`,
  OECT data processing, citation management, or quick single-turn analysis tasks.
---

# Protocol Orchestrator — Master 5-Stage State Machine (`/proto-run`)

Coordinates the complete 5-stage, 4-gate protocol engineering pipeline with
deterministic contract locking, evidence provenance checks, cold-start red-team
and VETO auditing, and hard convergence enforcement (`max_veto_cycles = 2`).

## 1. Run Directory Setup & Workspace Hygiene

1. Confirm the user's target `<run_dir>` (a dedicated protocol run folder or
   conversation scratch directory). **NEVER** create `.agents/` or `GEMINI.md`
   inside user scientific repositories or workspaces.
2. Initialize `<run_dir>` via [gate_guard.py](../../scripts/gate_guard.py):
   ```bash
   python3 <plugin_root>/scripts/gate_guard.py init --run-dir <run_dir>
   ```
3. Capture the user's neutral problem statement and verified local fact paths in
   `<run_dir>/00_problem_seed.md` without proposing any protocol steps or recipes.

## 2. State-Machine Inspection & Routing

Inspect `<run_dir>` artifacts on disk and resume from the first incomplete gate:

| Disk State in `<run_dir>` | Active Stage | Runbook to Follow | Required Gate Exit |
| :--- | :--- | :--- | :--- |
| No `01_risk_ledger.md` | **Stage 1: Stress** | [proto-stress](../../references/stage1_stress.md) | `audit-stage --stage 1 --json` exit 0 + **Gate 1** user review |
| No `.contract.sha256` or lock invalid | **Stage 2: Grill & Lock** | [proto-grill](../../references/stage2_grill.md) | `lock-contract --max-veto 2` + `audit-stage --stage 2 --json` exit 0 + **Gate 2** sign-off |
| No `03_protocol_blueprint.md` | **Stage 3: Blueprint** | [proto-plan](../../references/stage3_plan.md) | `verify-lock` + `audit-stage --stage 3 --json` exit 0 + **Gate 3** user proceed |
| No `04_candidate_protocol.md` / `04_evidence_manifest.md` | **Stage 4: Execute** | [proto-swarm](../../references/stage4_swarm.md) | `verify-lock` + `audit-stage --stage 4 --json` exit 0 (+ optional `sci_audit.py`) |
| No verified `PASS` in `05_judge_verdict.json` | **Stage 5: VETO Judge** | [proto-judge](../../references/stage5_judge.md) | `check-verdict --bump-round` exit 0 (`PASS`, `critical_count == 0`, `minor_count <= 2`) |

Always verify contract immutability before entering Stages 3, 4, or 5:
```bash
python3 <plugin_root>/scripts/gate_guard.py verify-lock --run-dir <run_dir>
```
If `verify-lock` exits 2 (`CONTRACT_TAMPERED`), halt immediately and escalate to
the user; never continue against a modified or unlocked `02_boundary_contract.md`.

## 3. Gate Handoffs & Human Checkpoint Cues

Structural cold-start isolation is achieved via `run_workflow` scripts
([wf_stage1_stress.py](../../scripts/wf_stage1_stress.py),
[wf_stage5_judge.py](../../scripts/wf_stage5_judge.py)) and fresh read-only
subagents—NEVER attempt to call chat UI slash commands programmatically.

- **Gate 1 (After Stage 1)**: Present `<run_dir>/01_risk_ledger.md` and ask the
  user to approve proceeding to Stage 2. Print this cue:
  > **Human Checkpoint Cue (Optional UI Action):** Type `/compact` in chat to
  > clear exploration noise, then begin Stage 2 attaching `@<run_dir>/01_risk_ledger.md`.
- **Gate 2 (After Stage 2 Lock)**: Immediately after `lock-contract` exits 0,
  print this mandatory cue and pause for the user's next turn:
  > **Human Checkpoint Cue (Recommended UI Action):** Contract is SHA-256 locked.
  > Type `/compact` in chat now, then start Stage 3 attaching
  > `@<run_dir>/02_boundary_contract.md` and `@<run_dir>/01_risk_ledger.md`.
- **Gate 3 (After Stage 3 Blueprint)**: Present `<run_dir>/03_protocol_blueprint.md`
  highlighting `[LITERATURE-NEEDED]` items, `[PILOT-NEEDED: <range>]` items, and
  the `Track A` / `Track B1` / `Track B2` triage choice. Wait for user approval
  before executing Stage 4.
- **Gate 4 (After Stage 4 Assembly)**: Confirm `audit-stage --stage 4 --json`
  reports 0 `CRITICAL` findings and 0 unresolved `[LITERATURE-NEEDED]` tags. Run
  [sci_audit.py](../../scripts/sci_audit.py) when scientific figures, PDFs, SVGs,
  citations, or repo deliverables are produced (for MATLAB `labplot.m` Helvetica PDFs,
  omit `coreldraw-pdf` via `--checks fingerprint,coreldraw-svg,zotero-cite,hygiene`
  or run `rchain review figure --source-tool matlab` instead):
  ```bash
  python3 <plugin_root>/scripts/sci_audit.py --target <target_path> --checks all --json
  ```

## 4. Stage 5 Verdict Routing & Final Freeze

For independent cross-model Stage 5 verification, `rchain review protocol`
(documented in [proto-judge](../../references/stage5_judge.md) §2.5) may be used in
place of [wf_stage5_judge.py](../../scripts/wf_stage5_judge.py); it enforces
the identical 4-file allowlist, `05_judge_verdict_schema.json`, and
`gate_guard.py check-verdict --bump-round` mechanical override.

Inspect `<run_dir>/05_judge_verdict.json` and the `gate_guard.py check-verdict`
exit code:

- **Exit 0 (`PASS`)**: `mechanical_audit_passed == true`, `critical_count == 0`,
  and `minor_count <= 2`. Synthesize `<run_dir>/FINAL_protocol.md` containing:
  1. The frozen executable protocol (derived verbatim from `04_candidate_protocol.md`
     with verified `04_evidence_manifest.md` provenance);
  2. A printable 1-page bench execution checklist;
  3. The Pilot Go/No-Go gate table mapped to `02_boundary_contract.md` Table 3;
  4. When the protocol is a wet-lab plan for an active project, also synchronize the
     archival LabNotebook entry (`~/LabNotebook/entries/`) and A4 pure-black PDF report
     (`<workspace>/09_LabNotebook/实验计划报告_*.pdf`) per `[C-PLAN-DUAL-001]`.
- **Exit 1 (`CONDITIONAL_REVISE`)**: Allowed ONLY while `round < max_veto_cycles`.
  Return to [proto-swarm](../../references/stage4_swarm.md) to patch ONLY the cited
  `defects[]`, re-verify Gate 4, then re-run [proto-judge](../../references/stage5_judge.md).
- **Exit 2 (`REJECT` or `escalate_to_stage_2: true`)**: Hard stop after
  `max_veto_cycles = 2` or on unrecoverable contract/feasibility failure. Stop
  Stage 4 patching and escalate to [proto-grill](../../references/stage2_grill.md) to
  renegotiate and re-lock `02_boundary_contract.md` with the user.

## 5. Reference Index

- Schemas & Templates:
  [01_risk_ledger_template.md](../../references/01_risk_ledger_template.md) |
  [02_boundary_contract_template.md](../../references/02_boundary_contract_template.md) |
  [03_protocol_blueprint_template.md](../../references/03_protocol_blueprint_template.md) |
  [04_evidence_manifest_template.md](../../references/04_evidence_manifest_template.md) |
  [05_judge_verdict_schema.json](../../references/05_judge_verdict_schema.json) |
  [swarm_channel_playbook.md](../../references/swarm_channel_playbook.md)
- Validators & Workflows:
  [gate_guard.py](../../scripts/gate_guard.py) |
  [sci_audit.py](../../scripts/sci_audit.py) |
  [wf_stage1_stress.py](../../scripts/wf_stage1_stress.py) |
  [wf_stage4_fanout.py](../../scripts/wf_stage4_fanout.py) |
  [wf_stage5_judge.py](../../scripts/wf_stage5_judge.py)
