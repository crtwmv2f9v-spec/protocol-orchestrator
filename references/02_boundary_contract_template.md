# 02_boundary_contract.md — Frozen Boundary Contract

**Status:** DRAFT (Replace all placeholders, confirm with user at Gate 2, then freeze with `gate_guard.py lock-contract --run-dir <run_dir> --max-veto 2`)  
**Problem Seed:** `00_problem_seed.md`  
**Risk Ledger:** `01_risk_ledger.md`  
**Hard Convergence Cap:** `max_veto_cycles = 2`

> **IMMUTABILITY RULE:** Once locked via `gate_guard.py lock-contract`, `02_boundary_contract.md` is protected by SHA-256 in `.contract.sha256`. Any post-freeze edit triggers `CONTRACT_TAMPERED` (`CRITICAL`) at Stages 3, 4, and 5. Modifying this contract requires explicit user escalation back to Stage 2 (`/proto-grill`) and re-locking.

---

## Table 1: Hard Constraints (Non-Negotiable)

| Constraint ID | Dimension | Locked Requirement |
| :--- | :--- | :--- |
| HC-1 | Experimental Scope & System | `<Exact biological/chemical/physical system, sample type, and hypothesis boundary>` |
| HC-2 | Instrument & Facility Bounds | `<Exact available instruments, channels, temperature/voltage/assay limits, biosafety tier>` |
| HC-3 | Sample, Budget & Timeline Ceiling | `<Hard upper bounds on sample count, reagent budget, operator hours, and total duration>` |
| HC-4 | Evidence & Grounding Policy | Every key parameter in `03_protocol_blueprint.md` and `04_candidate_protocol.md` must carry `[VERIFIED: EV-xxx]`, `[LITERATURE-NEEDED]` (Stage 3 only), or `[PILOT-NEEDED: <range>]`. Zero `[LITERATURE-NEEDED]` tags may remain at Gate 4. |
| HC-5 | Hard Convergence Cap | `max_veto_cycles = 2`. Stage 5 `PASS` requires `mechanical_audit_passed == true`, `critical_count == 0`, and `minor_count <= 2`. Failing to pass within 2 rounds forces `REJECT` and escalation back to Stage 2 (`/proto-grill`). |
| HC-6 | Workspace & Output Hygiene | Store run artifacts solely inside `<run_dir>`. Never silently write `.agents/` or `GEMINI.md` into user scientific repositories; strip AI tool fingerprints and temporary lock files (`._*`, `~$*.docx`). |

---

## Table 2: Controls & Anti-Artifact Redlines

| Redline ID | Target Artifact / Failure Mode | Mandatory Control |
| :--- | :--- | :--- |
| AR-1 | `<Primary confounder from 01_risk_ledger.md (e.g., RA-1)>` | `<Mandatory positive, negative, vehicle, sham, or blank control and acceptance behavior>` |
| AR-2 | `<Measurement drift / batch / order bias (e.g., RA-2)>` | `<Mandatory randomization, blinding, calibration standard, or drift-check cadence>` |
| AR-3 | Hallucination & Fake Precision | Zero fabricated DOIs, citations, or ungrounded numeric precision. Every `[VERIFIED: EV-xxx]` tag in `04_candidate_protocol.md` must resolve to an exact row in `04_evidence_manifest.md` with a verifiable locator; unverified values must be downgraded to `[PILOT-NEEDED: <range>]`. |
| AR-4 | Context Contamination & Goalpost Moving | Freeze contract SHA-256 before Stage 3; enforce cold-start Stage 4 workers (no `fork`); run Stage 5 Judge strictly cold-start outside any Stage 4 swarm reading ONLY the 4 allowlisted files + deterministic audit outputs. |

---

## Table 3: Quantitative Acceptance Criteria (Go/No-Go)

| Metric ID | Verification Check / Primary Endpoint | Pass Threshold (Go) | Abort / Fail Condition (No-Go) |
| :--- | :--- | :--- | :--- |
| AC-1 | `<Primary quantitative endpoint or assay metric>` | `<Exact numerical pass threshold, e.g., SNR >= 10, Z' >= 0.5, power >= 0.80 at alpha = 0.05>` | `<Exact numerical abort condition>` |
| AC-2 | `<Reproducibility / precision / calibration check>` | `<Exact intra-/inter-batch CV%, recovery%, or drift ceiling>` | `<Exact rejection threshold>` |
| AC-3 | Deterministic Gate & Evidence Audit | `gate_guard.py audit-stage --stage 4 --json` returns `critical_count == 0` (0 unresolved `[LITERATURE-NEEDED]`, 100% `[VERIFIED: EV-xxx]` manifest coverage, 0 `BLACKLIST` leaks). | Any `CRITICAL` finding blocks Stage 5 `PASS`. |
| AC-4 | Cold-Start Stage 5 VETO Verdict | `wf_stage5_judge.py` + `gate_guard.py check-verdict` returns `PASS` (`critical_count == 0`, `minor_count <= 2`) within `<= 2` rounds. | `CONDITIONAL_REVISE` (round < 2) or forced `REJECT` + Stage 2 escalation (round >= 2). |

---

## Table 4: Do-Not-Do Blacklist (Negative Constraints)

> **PARSER SYNTAX FOR `gate_guard.py`:** Put each literal forbidden reagent, assay, shortcut, or phrase inside a ``BLACKLIST: <term>`` token on its `DO-NOT-*` line below. Replace placeholder tokens before running `lock-contract` — `gate_guard.py audit-stage --stage 4` deterministically flags any occurrence of a `BLACKLIST:` term in `04_candidate_protocol.md` as `CRITICAL`.

- **DO-NOT-1**: Never use `<forbidden reagent, solvent, or assay>` — `BLACKLIST: <forbidden_term_1>`
- **DO-NOT-2**: Never substitute `<unvalidated shortcut or equipment workaround>` — `BLACKLIST: <forbidden_term_2>`
- **DO-NOT-3**: Never apply `<forbidden statistical hack, post-hoc exclusion, or unapproved tool>` — `BLACKLIST: <forbidden_term_3>`
- **DO-NOT-4**: Never modify locked Gate 2 contract constraints or drop mandatory controls listed in Table 2 without explicit Stage 2 escalation.

---

## Gate 2 Lock & Human Handoff Checklist

1. User confirms all 4 tables above and replaces every `<placeholder>` value.
2. Run deterministic contract lock:
   ```bash
   python3 scripts/gate_guard.py lock-contract --run-dir <run_dir> --max-veto 2
   ```
3. **Human Checkpoint:** Run `/compact` in your chat UI before starting Stage 3 (`/proto-plan`) so blueprint synthesis reads cleanly from the locked contract without Stage 1–2 negotiation noise.
