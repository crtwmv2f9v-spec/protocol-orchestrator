# Protocol Orchestrator (`protocol-orchestrator`)

Explicit opt-in **5-stage, 4-gate** scientific experimental protocol design, deterministic contract locking, and cold-start VETO verification plugin for Antigravity.

## Core Design Guarantees

- **Strict Explicit Opt-In Only:** Skills trigger ONLY when you invoke `/proto-*` explicitly. Zero auto-triggering on routine coding, `/labnote`, `/oect-keithley`, or `/cite`.
- **Zero Rules Budget Overhead & Zero Hooks:** Ships with **no** `hooks.json` and **no** `rules/AGENTS.md` (0 bytes consumed from global rules budgets).
- **Zero Built-In Collisions:** All 6 skills are prefixed `proto-*` and never shadow built-in `/swarm`, `/plan`, `/grill-me`, or `/compact`.
- **Workspace Hygiene:** Every protocol run writes its numbered SSOT artifacts (`00`–`05`, `.contract.sha256`, `FINAL_protocol.md`) exclusively inside your chosen `<run_dir>` (or conversation scratch directory) — never silently injecting `.agents/` or `GEMINI.md` into your scientific repositories.
- **Deterministic Enforcement + Hard Convergence Cap:** `scripts/gate_guard.py` enforces SHA-256 contract locks, zero unresolved `[LITERATURE-NEEDED]` tags at Gate 4, `BLACKLIST:` leak scanning, mechanical override of soft Stage 5 `PASS` verdicts, and a hard cap of `max_veto_cycles = 2`.

---

## 5-Stage, 4-Gate Workflow Overview

| Stage | Slash Command | Primary Purpose | Gate / Mechanical Lock | SSOT Artifacts Produced |
| :---: | :--- | :--- | :--- | :--- |
| **Master** | `/proto-run` | State-machine coordinator: inspects `<run_dir>` and routes through Stages 1–5 and all human approval gates. | Enforces every stage gate sequentially | Manages entire `<run_dir>` lifecycle |
| **Stage 1** | `/proto-stress` | Multi-lens cold-start red-team stress test (`wf_stage1_stress.py`) — identifies premise flaws, confounders, FMEA bottlenecks, and unknowns (**zero recipes allowed**). | **Gate 1:** `gate_guard.py audit-stage --stage 1` + user review | `00_problem_seed.md`, `01_risk_ledger.md` |
| **Stage 2** | `/proto-grill` | Structured trade-off grilling & hard constraint capture across 4 mandatory tables (Constraints, Controls, Acceptance Criteria, Do-Not-Do Blacklist). | **Gate 2:** `gate_guard.py lock-contract --max-veto 2` (SHA-256 freeze) | `02_boundary_contract.md`, `.contract.sha256` |
| **Stage 3** | `/proto-plan` | Evidence-tagged experimental blueprint (`[VERIFIED: EV-xxx]`, `[LITERATURE-NEEDED]`, `[PILOT-NEEDED: <range>]`), Pilot Go/No-Go gates, and 3-tier parallelism triage. | **Gate 3:** `gate_guard.py audit-stage --stage 3` + user approval of Track A / B1 / B2 | `03_protocol_blueprint.md` |
| **Stage 4** | `/proto-swarm` | Controlled protocol drafting router: **Track A** (Sequential), **Track B1** (`wf_stage4_fanout.py`), or **Track B2** (native `swarm` per `references/swarm_channel_playbook.md`). | **Gate 4:** `gate_guard.py audit-stage --stage 4 --json` (`critical_count == 0`) + optional `sci_audit.py` | `04_candidate_protocol.md`, `04_evidence_manifest.md` |
| **Stage 5** | `/proto-judge` | Cold-start read-only VETO Judge (`wf_stage5_judge.py`) outside any swarm, reading ONLY the 4 allowlisted files + deterministic audit JSON. | **Final Gate:** `gate_guard.py check-verdict --bump-round` (`PASS` requires `critical == 0`, `minor <= 2`, round `<= 2`) | `05_judge_verdict.json`, `05_judge_verdict.md`, and (on `PASS` only) `FINAL_protocol.md` |

---

## Slash Commands Reference

1. **`/proto-run`** — Start here for end-to-end orchestration. Inspects `<run_dir>`, identifies the current stage/gate, runs deterministic `gate_guard.py` checks, pauses at each human approval gate, and freezes `FINAL_protocol.md` (with a printable 1-page bench checklist and Pilot Go/No-Go gate table) only after a verified Stage 5 `PASS`.
2. **`/proto-stress`** — Run standalone Stage 1 red-teaming via `scripts/wf_stage1_stress.py` (3 parallel cold-start lenses: *Mechanistic & Premise Skeptic*, *Experimental Artifact & Confounder Hunter*, *Feasibility & FMEA Analyst*). Strictly forbids proposing step-by-step recipes.
3. **`/proto-grill`** — Run standalone Stage 2 trade-off interrogation to fill all 4 mandatory tables in `02_boundary_contract.md` (including explicit `BLACKLIST: <term>` negative constraints) and freeze `.contract.sha256`.
4. **`/proto-plan`** — Run standalone Stage 3 blueprint synthesis, binding unknown parameters to `[LITERATURE-NEEDED]` or `[PILOT-NEEDED: <range>]` + Pilot Go/No-Go gates, and triaging Stage 4 into `Track A`, `Track B1`, or `Track B2`.
5. **`/proto-swarm`** — Run standalone Stage 4 protocol drafting along the approved track. For Track B2, enforces cold-start workers (banning `fork`), channel isolation (`#lit`, `#sop`, `#controls`, `#stats`, quiet `main`), 1:2–4 read-only `cross-checker`, and strict exclusion of Stage 5 Judge from the swarm.
6. **`/proto-judge`** — Run standalone Stage 5 cold-start VETO auditing via `scripts/wf_stage5_judge.py`. Any mechanical audit `CRITICAL` finding overrides a soft `PASS`. Failing to pass within `max_veto_cycles = 2` forces `REJECT` with `escalate_to_stage_2: true` back to `/proto-grill`.

---

## Human `/compact` Checkpoints

> **Important Distinction:** Antigravity UI slash commands such as `/compact` are **human-triggered actions** — agents never run `/compact` programmatically. Structural isolation (cold-start `run_workflow` scripts, no-`fork` swarm workers, and 4-file Stage 5 allowlisting) protects subagents automatically; human `/compact` checkpoints additionally keep your main coordinator chat clean and low-noise.

Run `/compact` manually in your chat UI at these three recommended checkpoints:

1. **After Gate 2 Lock (Between `/proto-grill` and `/proto-plan`):** Once `02_boundary_contract.md` is frozen with `.contract.sha256`, run `/compact` so Stage 3 planning anchors strictly on the locked contract instead of Stage 1–2 debate history.
2. **After Gate 4 Audit (Between `/proto-swarm` and `/proto-judge`):** Once Stage 4 drafts are assembled, any Track B2 swarm is closed, and `gate_guard.py audit-stage --stage 4 --json` exits `0`, run `/compact` before invoking `/proto-judge`.
3. **On Forced `REJECT` Escalation (After 2 VETO Cycles):** If Stage 5 exhausts `max_veto_cycles = 2` and sets `escalate_to_stage_2: true`, run `/compact` before re-entering `/proto-grill` so revised contract negotiation is not anchored to the rejected candidate protocol.

---

## CLI Quick Reference

All scripts use pure Python 3.8+ standard library with dynamic path resolution (run from the plugin root directory, or specify the full script path).

### 1. Deterministic Gate & Contract Guard (`scripts/gate_guard.py`)

```bash
# Initialize a protocol run directory and empty .gate_state.json
python3 scripts/gate_guard.py init --run-dir <dir>

# Validate all 4 contract tables, extract BLACKLIST terms, and freeze .contract.sha256
python3 scripts/gate_guard.py lock-contract --run-dir <dir> --max-veto 2

# Verify 02_boundary_contract.md SHA-256 integrity (exit 0 match; exit 2 CONTRACT_TAMPERED)
python3 scripts/gate_guard.py verify-lock --run-dir <dir>

# Run deterministic stage audit (stages 1..5); exit 0 if critical_count == 0, else exit 2
python3 scripts/gate_guard.py audit-stage --run-dir <dir> --stage <1|2|3|4|5> --json

# Validate Stage 5 verdict schema, enforce mechanical override & round cap
# Exit codes: 0 = PASS, 1 = CONDITIONAL_REVISE, 2 = REJECT or schema error
python3 scripts/gate_guard.py check-verdict --run-dir <dir> --verdict-json <dir>/05_judge_verdict.json --bump-round
```

### 2. Modular Scientific Artifact Auditor (`scripts/sci_audit.py`)

```bash
# Run selected checks (or 'all' auto-selected by file extension); exit 0 pass, exit 2 CRITICAL
python3 scripts/sci_audit.py \
  --target <file_or_dir> \
  --checks <comma_list|all> \
  [--zotero-lib ~/CiteLibrary/library.json] \
  [--strict-zotero] \
  [--exclude <glob_or_substr>] \
  [--json]
```

Supported `--checks` tokens:
- `fingerprint` — Scans text/code/markdown/SVG/XML for forbidden AI tool watermarks or local tooling path leaks.
- `coreldraw-pdf` — Audits raw PDF `/BaseFont` entries for CorelDRAW-safe Arial fonts (zero TeX `CM*` / `Nimbus` / `Helvetica` / `Italic` / `Oblique`).
- `coreldraw-svg` — Audits `.svg` XML for `NaN`/`inf`/complex coordinates, italic/oblique `font-style`, forbidden elements (`<marker>`, `<clipPath>`, `<mask>`, `<filter>`, `<use>`, `<symbol>`), gradient `stroke`, and `fill="url(#...)"` + `fill-opacity` conflicts.
- `zotero-cite` — Verifies every `[[CiteKey]]` token against `--zotero-lib` (`~/CiteLibrary/library.json`; add `--strict-zotero` to treat a missing library file as `CRITICAL`).
- `hygiene` — Detects macOS `._*` sidecar files, Word `~$*.docx` locks, and stray `.agents/` or `GEMINI.md` artifacts inside a target scientific project directory.
- `all` — Runs every applicable check automatically by file extension.

### 3. Validator Unit Tests (`tests/test_validators.py`)

```bash
python3 -m unittest discover -s tests -v
```

---

## Plugin Directory Map

- [plugin.json](plugin.json) — Minimal plugin manifest (`protocol-orchestrator`).
- [references/01_risk_ledger_template.md](references/01_risk_ledger_template.md) — Stage 1 5-section red-team risk ledger template.
- [references/02_boundary_contract_template.md](references/02_boundary_contract_template.md) — Stage 2 4-table contract template with `BLACKLIST: <term>` parser syntax.
- [references/03_protocol_blueprint_template.md](references/03_protocol_blueprint_template.md) — Stage 3 blueprint template with evidence tags, Pilot Go/No-Go gates, and 3-tier triage.
- [references/04_evidence_manifest_template.md](references/04_evidence_manifest_template.md) — Stage 4 5-column verifiable evidence manifest template.
- [references/05_judge_verdict_schema.json](references/05_judge_verdict_schema.json) — Draft-07 JSON Schema for Stage 5 VETO verdicts.
- [references/swarm_channel_playbook.md](references/swarm_channel_playbook.md) — Stage 4 Track B2 native swarm channel & anti-contamination playbook.
- `scripts/gate_guard.py`, `scripts/sci_audit.py`, `scripts/wf_stage1_stress.py`, `scripts/wf_stage4_fanout.py`, `scripts/wf_stage5_judge.py` — Deterministic validators and reusable `run_workflow` scripts.
- `skills/proto-run/` + `references/stage1_stress.md`..`stage5_judge.md` — Unified `proto-run` skill with `stage` routing parameter.
- `tests/test_validators.py` — Full `unittest` verification suite.
