# Stage 3: Protocol Blueprint & Parallelism Triage (`/proto-plan`)

Translates the SHA-256 locked Boundary Contract (`02_boundary_contract.md`) into
an executable, evidence-tagged architecture (`03_protocol_blueprint.md`) and
determines the Stage 4 execution track (`Track A`, `Track B1`, or `Track B2`).

## 1. Mandatory Lock Pre-Flight

Before reading or designing anything, verify the Gate 2 lock via
[gate_guard.py](../scripts/gate_guard.py):

```bash
python3 <plugin_root>/scripts/gate_guard.py verify-lock --run-dir <run_dir>
```

- If `verify-lock` exits 2 (`CONTRACT_TAMPERED` or missing `.contract.sha256`),
  **STOP IMMEDIATELY** and report the failure to the user. Return to
  [proto-grill](./stage2_grill.md) to resolve and lock the contract first.
- Read ONLY `<run_dir>/02_boundary_contract.md`, `<run_dir>/01_risk_ledger.md`,
  and [03_protocol_blueprint_template.md](./03_protocol_blueprint_template.md).
- Store all outputs strictly in `<run_dir>`; NEVER write `.agents/` or
  `GEMINI.md` into user workspaces.

## 2. Required Blueprint Sections (`03_protocol_blueprint.md`)

Write `<run_dir>/03_protocol_blueprint.md` matching
[03_protocol_blueprint_template.md](./03_protocol_blueprint_template.md)
with all 4 core sections:

1. **Group / Module Matrix & Ownership**:
   - Define experimental groups (negative/positive controls, treatment arms,
     replicates `n`, blinding/randomization order) OR disjoint module/file
     ownership tables with zero overlapping write targets.
   - Trace every control and redline back to `02_boundary_contract.md` Table 2
     and verify zero violations of Table 4 (`Do-Not-Do` blacklist).
2. **Execution DAG & Pilot Go/No-Go Gates**:
   - Lay out sequential dependency phases and explicit early-abort pilot gates
     that validate high-risk steps cheaply before full-scale execution.
3. **Mandatory Evidence & Uncertainty Tagging (Anti-Hallucination Redline)**:
   Tag EVERY quantitative parameter, concentration, voltage, timing, or design
   assumption with exactly one standard tag:
   - `[VERIFIED: <EV-ID>]` — supported by a verified local file, datasheet,
     labnote, or DOI citation;
   - `[LITERATURE-NEEDED]` — requires Stage 4 verifiable lookup (ZERO
     `[LITERATURE-NEEDED]` tags may survive Gate 4);
   - `[PILOT-NEEDED: <range>]` — empirical parameter bounded by a safe pilot
     sweep range rather than invented fake precision.
4. **3-Tier Parallelism Triage Decision**:
   Explicitly declare one of `Track A`, `Track B1`, or `Track B2` with a brief
   rationale against these criteria:

| Track | Engine | Select When |
| :--- | :--- | :--- |
| **Track A** | Sequential in-turn execution | `< 3` tightly coupled tasks, single domain, or small scope where parallel setup costs exceed benefit. |
| **Track B1** | `run_workflow` ([wf_stage4_fanout.py](../scripts/wf_stage4_fanout.py)) | `>= 2` orthogonal, schema-structured read/research/drafting tasks with deterministic aggregation and no cross-worker negotiation. |
| **Track B2** | Built-in `swarm` ([swarm_channel_playbook.md](./swarm_channel_playbook.md)) | `>= 3` strongly orthogonal modules with disjoint file ownership AND cross-domain synthesis or high interface-parity risk needing a read-only `cross-checker`. |

## 3. Gate 3 Mechanical Audit

Validate the drafted blueprint via [gate_guard.py](../scripts/gate_guard.py):

```bash
python3 <plugin_root>/scripts/gate_guard.py audit-stage --run-dir <run_dir> --stage 3 --json
```

Verify exit code 0:
- `verify-lock` succeeds;
- `03_protocol_blueprint.md` contains an explicit triage label (`Track A`,
  `Track B1`, or `Track B2`);
- Standard evidence tags (`[VERIFIED`, `[LITERATURE-NEEDED]`, `[PILOT-NEEDED`)
  are present and cleanly formatted.

## 4. Gate 3 User Approval & Handoff

Present a concise summary of `<run_dir>/03_protocol_blueprint.md` highlighting:
- All `[LITERATURE-NEEDED]` items slated for Stage 4 verification;
- All `[PILOT-NEEDED: <range>]` ranges and Pilot Go/No-Go thresholds;
- The chosen Stage 4 execution track (`Track A` / `Track B1` / `Track B2`).

Wait for the user's explicit Gate 3 approval before handing off to Stage 4
([proto-swarm](./stage4_swarm.md)). Never attempt to call chat UI slash
commands programmatically.
