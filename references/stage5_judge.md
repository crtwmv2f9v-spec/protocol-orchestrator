# Stage 5: Cold-Start Adversarial VETO Judge (`/proto-judge`)

Executes an isolated, read-only adversarial audit of the Stage 4 candidate
protocol against the locked Boundary Contract and deterministic validator
outputs, enforcing mechanical override and the hard `max_veto_cycles = 2` cap.

## 1. Non-Negotiable Isolation & Convergence Redlines

- **STRICT COLD-START EXILE**: The Stage 5 Judge MUST NEVER join a Stage 4 swarm
  board, MUST NEVER read Stage 4 swarm chat logs or parent conversation history,
  and MUST NEVER edit any candidate file.
- **EXACT 4-FILE ALLOWLIST**: Judge sees verbatim text of ONLY 4 disk files plus
  deterministic validator JSON:
  1. `<run_dir>/02_boundary_contract.md`
  2. `<run_dir>/01_risk_ledger.md`
  3. `<run_dir>/04_candidate_protocol.md`
  4. `<run_dir>/04_evidence_manifest.md`
- **4 AUDIT DIMENSIONS**: Evaluates **D1** Hallucination & Evidence Integrity
  (`d1_hallucination`), **D2** Dual Artifacts & Control Redlines
  (`d2_dual_artifacts`), **D3** Boundary Contract Compliance
  (`d3_contract_compliance`), and **D4** Bench Feasibility
  (`d4_bench_feasibility`) against
  [05_judge_verdict_schema.json](./05_judge_verdict_schema.json).
- **HARD CONVERGENCE CAP (`max_veto_cycles = 2`)**: `PASS` is strictly forbidden
  unless `mechanical_audit_passed == true`, `critical_count == 0`, and
  `minor_count <= 2`. Reaching `round >= max_veto_cycles` without `PASS` forces
  `REJECT` with `escalate_to_stage_2: true`.

## 2. Primary Execution: Cold-Start `run_workflow` (Mandatory Default)

Invoke [wf_stage5_judge.py](../scripts/wf_stage5_judge.py) via `run_workflow`:

```text
run_workflow(
  ScriptPath="<plugin_root>/scripts/wf_stage5_judge.py",
  Args={
    "run_dir": "<run_dir>",
    "round": 1,
    "sci_target": "<optional_target_file_or_dir>",
    "sci_checks": "all",
    "hygiene_target": "<optional_full_root_for_hygiene_audit>",
    "blacklist_terms": ["<optional_explicit_forbidden_term>"]
  },
  Description="Stage 5 cold-start VETO Judge audit (Round 1)"
)
```

Increment `"round"` to `2` on a re-audit after `CONDITIONAL_REVISE`.
What [wf_stage5_judge.py](../scripts/wf_stage5_judge.py) enforces automatically:
1. Runs `gate_guard.py verify-lock --run-dir <run_dir>`,
   `gate_guard.py audit-stage --run-dir <run_dir> --stage 4 --json`, and
   optional `sci_audit.py --target <sci_target> --checks <sci_checks> --json`
   via `subprocess`.
2. Loads verbatim text of ONLY the 4 allowlisted disk files.
3. Spawns a single cold-start read-only `agent(type_name="research", schema=VERDICT_SCHEMA, role="Stage 5 Cold-Start VETO Judge")`
   constrained to [05_judge_verdict_schema.json](./05_judge_verdict_schema.json).
4. Enforces mechanical override & round tracking via
   `gate_guard.py check-verdict --run-dir <run_dir> --verdict-json <path> --bump-round`,
   writing `<run_dir>/05_judge_verdict.json` and `<run_dir>/05_judge_verdict.md`.

## 2.5 Cross-Model Independent CLI Runner (External Cold-Start Judge)

When independent cross-model verification is desired for Stage 5, run the
external CLI judge directly via `rchain review protocol`:

```bash
rchain review protocol \
  --run-dir <run_dir> \
  --round 1 \
  [--sci-target <optional_target_file_or_dir>] \
  [--sci-checks all] \
  [--hygiene-target <optional_full_root_for_hygiene_audit>] \
  [--blacklist-term <optional_explicit_forbidden_term>]
```

It enforces the exact same mechanical pre-audits (`gate_guard.py verify-lock`,
`audit-stage --stage 4`, optional `sci_audit.py`), reads verbatim ONLY the 4
allowlisted SSOT files, constrains output via
[05_judge_verdict_schema.json](./05_judge_verdict_schema.json),
and applies `gate_guard.py check-verdict --bump-round` to emit
`05_judge_verdict.json` and `05_judge_verdict.md` with identical exit codes
(`0 = PASS`, `1 = CONDITIONAL_REVISE`, `2 = REJECT`, `4 = AUTH_REQUIRED`).

## 3. Fallback Execution (Only If `run_workflow` Is Unavailable)

1. Run deterministic auditors via [gate_guard.py](../scripts/gate_guard.py)
   and [sci_audit.py](../scripts/sci_audit.py):
   ```bash
   python3 <plugin_root>/scripts/gate_guard.py verify-lock --run-dir <run_dir>
   python3 <plugin_root>/scripts/gate_guard.py audit-stage --run-dir <run_dir> --stage 4 --json
   python3 <plugin_root>/scripts/sci_audit.py --target <target_path> --checks all --json
   ```
2. Spawn a fresh read-only `research` subagent (zero prior conversation context)
   passing verbatim ONLY the 4 allowlisted files + deterministic JSON outputs,
   requiring strict JSON matching [05_judge_verdict_schema.json](./05_judge_verdict_schema.json).
3. Save the verdict to `<run_dir>/05_judge_verdict.json`, render
   `<run_dir>/05_judge_verdict.md`, and run mechanical override enforcement:
   ```bash
   python3 <plugin_root>/scripts/gate_guard.py check-verdict --run-dir <run_dir> --verdict-json <run_dir>/05_judge_verdict.json --bump-round
   python3 <plugin_root>/scripts/gate_guard.py audit-stage --run-dir <run_dir> --stage 5 --json
   ```

## 4. Verdict Routing & Gate 5 Decision

Act strictly on the mechanically verified verdict and `check-verdict` exit code:

| Verdict | Exit Code | Mandatory Next Action |
| :--- | :---: | :--- |
| **`PASS`** | `0` | `critical_count == 0`, `minor_count <= 2`, `mechanical_audit_passed == true`. Present `05_judge_verdict.md` and emit `<run_dir>/FINAL_protocol.md` (executable protocol + printable 1-page bench checklist + Pilot Go/No-Go table) via [proto-run](../skills/proto-run/SKILL.md). |
| **`CONDITIONAL_REVISE`** | `1` | Allowed ONLY while `round < max_veto_cycles`. Hand off ONLY `defects[]` (`defect_id`, `location`, `conflict`, `minimal_fix`) back to [proto-swarm](./stage4_swarm.md) for surgical fixes, then re-run `/proto-judge` at `round + 1`. |
| **`REJECT`** | `2` | Contract tamper, fatal feasibility contradiction, or `round >= max_veto_cycles` without `PASS` (`escalate_to_stage_2: true`). Halt Stage 4 loops immediately and escalate to the user + [proto-grill](./stage2_grill.md) to renegotiate and re-lock Gate 2. |
