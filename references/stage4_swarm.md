# Stage 4: 3-Tier Execution Router & Candidate Assembly (`/proto-swarm`)

Executes the Gate 3 approved `03_protocol_blueprint.md` via the 3-tier router
(`Track A` / `Track B1` / `Track B2`), closes every `[LITERATURE-NEEDED]` item
with verifiable provenance, assembles `04_candidate_protocol.md` and
`04_evidence_manifest.md`, and passes Gate 4 mechanical + domain audits.

## 1. Mandatory Pre-Flight & Revision Scope

1. Verify contract immutability via [gate_guard.py](../scripts/gate_guard.py):
   ```bash
   python3 <plugin_root>/scripts/gate_guard.py verify-lock --run-dir <run_dir>
   ```
   Abort immediately on exit 2 (`CONTRACT_TAMPERED`).
2. Read `<run_dir>/02_boundary_contract.md`, `<run_dir>/03_protocol_blueprint.md`,
   and [04_evidence_manifest_template.md](./04_evidence_manifest_template.md).
3. If returning from a Stage 5 `CONDITIONAL_REVISE` verdict, also read
   `<run_dir>/05_judge_verdict.md` and patch **ONLY** the cited `defects[]`
   without altering passing sections or touching `02_boundary_contract.md`.
4. Store all protocol run artifacts in `<run_dir>`; NEVER write `.agents/` or
   `GEMINI.md` into user workspaces.

## 2. 3-Tier Execution Router

Follow the triage decision locked in `03_protocol_blueprint.md`:

### Track A — Sequential Execution
- Execute blueprint modules sequentially in-turn when tasks are tightly coupled
  or `< 3` independent units. Resolve all citations and compile candidate
  artifacts directly.

### Track B1 — Deterministic Parallel Fan-Out (`run_workflow`)
- Invoke [wf_stage4_fanout.py](../scripts/wf_stage4_fanout.py) via `run_workflow`:
  ```text
  run_workflow(
    ScriptPath="<plugin_root>/scripts/wf_stage4_fanout.py",
    Args={
      "run_dir": "<run_dir>",
      "tasks": [
        {
          "id": "task-1",
          "role": "Module Author",
          "focus": "Concrete orthogonal scope",
          "output_path": "<run_dir>/part_1.md",
          "allowed_inputs": ["<run_dir>/02_boundary_contract.md", "<run_dir>/03_protocol_blueprint.md"]
        }
      ]
    },
    Description="Stage 4 Track B1 deterministic parallel fan-out"
  )
  ```
- Each branch runs cold-start with per-branch `try/except` isolation (a single
  branch error never cancels siblings). Inspect failed branches, retry if
  needed, and assemble verified outputs into `04_candidate_protocol.md` and
  `04_evidence_manifest.md`.

### Track B2 — Untouched Built-in `swarm` (Anti-Contamination Protocol)
- **FIRST** read [swarm_channel_playbook.md](./swarm_channel_playbook.md)
  in full, then use the built-in `swarm` tools under these non-negotiable rules:
  1. **Zero `fork`**: NEVER pass `fork` (especially NEVER `fork:"coordinator"`).
     Every worker starts cold-start reading only explicit disk file paths.
  2. **Disjoint ownership & channels**: Assign non-overlapping write targets and
     isolate domain discussion (`#lit`, `#sop`, `#controls`, `#stats`), keeping
     `main` quiet for interface contracts and `[done]` handoffs.
  3. **Independent `cross-checker`**: Spawn 1 read-only `cross-checker` per 2–4
     authors; reference earlier decisions by `#seq`.
  4. **Stage 5 Judge Exile**: **NEVER** add Stage 5 Judge to the Stage 4 swarm!
     Land all verified outputs and kill all Stage 4 swarm workers before Stage 5.

## 3. Candidate Assembly & Evidence Closure

Produce two SSOT files in `<run_dir>`:
1. `<run_dir>/04_candidate_protocol.md`: Full executable protocol where **ZERO**
   `[LITERATURE-NEEDED]` tags remain. Every key parameter MUST be either:
   - `[VERIFIED: EV-xxx]` with a matching row in `04_evidence_manifest.md`, OR
   - `[PILOT-NEEDED: <range>]` with an explicit pilot sweep range and Go/No-Go gate.
2. `<run_dir>/04_evidence_manifest.md`: 5-column table matching
   [04_evidence_manifest_template.md](./04_evidence_manifest_template.md)
   (`EV-ID | Claim/Parameter | Source Type | Verifiable Locator (DOI / File:Line / LabNote ID) | Scope & Caveats`).

Confirm zero forbidden `Do-Not-Do` / `BLACKLIST:` terms from
`02_boundary_contract.md` appear in `04_candidate_protocol.md`.

## 4. Gate 4 Deterministic & Scientific Domain Audits

1. Run the mandatory Stage 4 mechanical audit via
   [gate_guard.py](../scripts/gate_guard.py):
   ```bash
   python3 <plugin_root>/scripts/gate_guard.py audit-stage --run-dir <run_dir> --stage 4 --json
   ```
   Fix every `CRITICAL` finding (unresolved `[LITERATURE-NEEDED]`, dangling
   `[VERIFIED: EV-xxx]` IDs, `BLACKLIST:` leaks, or lock errors) until exit 0.
2. When deliverables include manuscripts, scripts, CorelDRAW PDFs/SVGs, Zotero
   `[[CiteKey]]` tokens, or repo files, run [sci_audit.py](../scripts/sci_audit.py):
   ```bash
   python3 <plugin_root>/scripts/sci_audit.py --target <target_path> --checks all --json
   ```
   Supported `--checks` tokens: `fingerprint`, `coreldraw-pdf`, `coreldraw-svg`,
   `zotero-cite` (optional `--zotero-lib <path>` and `--strict-zotero`),
   `hygiene`, or `all` (optional `--exclude <pattern>`). Fix any `CRITICAL`
   report before proceeding.

## 5. Gate 4 Handoff

Once `audit-stage --stage 4 --json` exits 0 (and `sci_audit.py` exits 0 if
applicable), hand off cleanly to Stage 5 ([proto-judge](./stage5_judge.md)).
