# 03_protocol_blueprint.md — Stage 3 Experimental Architecture Blueprint & Parallelism Triage

**Status:** DRAFT (Pending Gate 3 Human Approval)  
**Contract Reference:** `02_boundary_contract.md` (Verified via `gate_guard.py verify-lock`)  
**Risk Ledger Reference:** `01_risk_ledger.md`

---

## 1. Evidence Tagging Policy (Mandatory)

Every critical experimental parameter, threshold, reagent concentration, timing, voltage/temperature setting, and statistical assumption in this blueprint MUST carry exactly one of the three tags below:

- `[VERIFIED: EV-001]` — Grounded in an audited, verifiable primary source (DOI, manufacturer datasheet, verified labnote ID, or local spec file:line) that will be recorded in `04_evidence_manifest.md`.
- `[LITERATURE-NEEDED]` — Permitted in Stage 3 ONLY to mark parameters requiring verifiable literature lookup during Stage 4. **Zero `[LITERATURE-NEEDED]` tags may survive into `04_candidate_protocol.md`** (each must be promoted to `[VERIFIED: EV-xxx]` or downgraded to `[PILOT-NEEDED: <range>]` before Gate 4).
- `[PILOT-NEEDED: <range>]` — Empirically uncertain parameter bounded by an explicit sweep range (e.g., `[PILOT-NEEDED: 10-100 uM]`) and linked to a mandatory Pilot Go/No-Go Gate in Section 4.

---

## 2. Experimental Group Matrix & Controls

Map every control redline (`AR-*`) and hard constraint (`HC-*`) from `02_boundary_contract.md` explicitly into the group matrix.

| Group ID | Condition / Treatment | Control Role (`AR-*` Mapping) | Key Parameters (Evidence-Tagged) | Biological `n` / Technical Replicates | Randomization & Blinding |
| :--- | :--- | :--- | :--- | :---: | :--- |
| G1 | `<Baseline / Negative / Vehicle Control>` | Negative / Vehicle (`AR-1`) | `<Solvent/buffer @ [VERIFIED: EV-001]; incubation [PILOT-NEEDED: 15-60 min]>` | `n = <N>`, `<R>` tech reps | Block-randomized; analyst blinded |
| G2 | `<Positive Reference Control>` | Positive (`AR-1`) | `<Validated reference dose @ [LITERATURE-NEEDED]>` | `n = <N>`, `<R>` tech reps | Block-randomized; analyst blinded |
| G3 | `<Primary Test Condition A>` | Experimental (`HC-1`) | `<Test dose [PILOT-NEEDED: 10-100 uM]; readout @ [VERIFIED: EV-002]>` | `n = <N>`, `<R>` tech reps | Block-randomized; analyst blinded |
| G4 | `<Drift / Sham / Blank Control>` | Anti-Artifact (`AR-2`) | `<Zero-sample / calibration blank run every K samples [VERIFIED: EV-003]>` | `<K>` periodic checks | Interleaved across run order |

---

## 3. Execution DAG & Module Dependencies

Define the end-to-end experimental workflow phases, synchronization gates, and (if parallel Stage 4 drafting is selected) strictly disjoint authoring ownership.

```mermaid
flowchart LR
    P0["Phase 0: Pre-Flight QC & Calibration"] --> P1["Phase 1: Pilot Range Sweep (PILOT-NEEDED Gates)"]
    P1 -->|Go| P2["Phase 2: Randomized Main Acquisition"]
    P1 -->|No-Go| ESC["Escalate to Stage 2 (/proto-grill)"]
    P2 --> P3["Phase 3: Blinded Analysis & QC Audit"]
```

### Disjoint Module Ownership Matrix (Required for Track B1 / Track B2)

| Module / Track | Exclusive Output Path (Zero Overlap) | Scope & Upstream Inputs |
| :--- | :--- | :--- |
| Literature & Provenance (`#lit`) | `<run_dir>/drafts/04a_lit_evidence.md` | Resolve every `[LITERATURE-NEEDED]` tag to `[VERIFIED: EV-xxx]` (with verifiable locator) or downgrade to `[PILOT-NEEDED: <range>]`. |
| Bench SOP & Instrumentation (`#sop`) | `<run_dir>/drafts/04b_bench_sop.md` | Step-by-step bench procedure, reagent prep, timing, instrument settings, and 1-page printable checklist. |
| Controls & FMEA Guardrails (`#controls`) | `<run_dir>/drafts/04c_controls_fmea.md` | Positive/negative/blank/drift controls, abort rules, Pilot Go/No-Go gates, and `01_risk_ledger.md` mitigation mapping. |
| Biostatistics & QC Pipeline (`#stats`) | `<run_dir>/drafts/04d_stats_qc.md` | Power calculation, randomization schedule, pre-registered outlier/exclusion criteria, and data QC scripts/checks. |

---

## 4. Parameter Provenance & Pilot Go/No-Go Gates

### 4A. Key Parameter Provenance Register

| Param ID | Parameter | Proposed Value / Sweep Range | Evidence Tag | Stage 4 Resolution Target |
| :--- | :--- | :--- | :--- | :--- |
| PR-1 | `<Primary fixed assay parameter>` | `<Exact verified value>` | `[VERIFIED: EV-001]` | Verify locator in `04_evidence_manifest.md` |
| PR-2 | `<Literature-dependent reference condition>` | `<Pending lookup>` | `[LITERATURE-NEEDED]` | Promote to `[VERIFIED: EV-xxx]` or downgrade to `[PILOT-NEEDED: <range>]` |
| PR-3 | `<Empirically unknown operating window>` | `<Bounded sweep range>` | `[PILOT-NEEDED: 10-100 uM]` | Bind to Pilot Gate `PG-1` below |

### 4B. Pilot Go/No-Go Gates

Every `[PILOT-NEEDED: <range>]` tag MUST bind to a concrete pilot mini-experiment before committing full study resources.

| Gate ID | Target Parameter | Mini-Pilot Design | Go Threshold (`AC-*` Mapping) | No-Go Action / Fallback |
| :--- | :--- | :--- | :--- | :--- |
| PG-1 | `PR-3` (`[PILOT-NEEDED: 10-100 uM]`) | `<3-point log dose screen, n=3 per point, plus vehicle + positive control>` | `<SNR >= 10, CV <= 15%, zero cytotoxicity/saturation (AC-1, AC-2)>` | `<Shift sweep range once; if still failing, halt and re-open Stage 2>` |

---

## 5. Statistical Power & Pre-Registered Analysis Plan

- **Primary Endpoint:** `<Exact quantitative metric tied to AC-1>`
- **Effect Size & Variance Basis:** `<Expected delta & SD — tagged [VERIFIED: EV-xxx] or [PILOT-NEEDED: variance pilot]>`
- **Power / Sample Size Calculation:** `<Test family, alpha, target power >= 0.80, multiplicity adjustment, and computed minimum biological n>`
- **Pre-Registered Exclusion & Outlier Rules:** `<Objective technical-failure criteria ONLY (e.g., positive control fail, instrument saturation) — never outcome-dependent exclusion>`

---

## 6. Stage 4 Parallelism Triage Decision

Evaluate the 3 objective criteria below before selecting the Stage 4 drafting track:

| Criterion | Question | Met? (`YES` / `NO`) | Rationale |
| :--- | :--- | :---: | :--- |
| C1 — Orthogonality | Are there `>= 3` genuinely orthogonal protocol modules with disjoint file ownership and zero shared-file edits? | `YES / NO` | `<Specify modules>` |
| C2 — Cross-Domain Depth | Does drafting span multiple independent specialist domains (e.g., literature verification, wet-lab/instrument SOP, controls/FMEA, biostatistics)? | `YES / NO` | `<Specify domains>` |
| C3 — Interface Parity Risk | Does cross-module consistency benefit from an independent read-only `cross-checker` before Stage 5? | `YES / NO` | `<Specify cross-module risks>` |

### 3-Tier Execution Router

| Track | When to Select | Execution Mechanism |
| :--- | :--- | :--- |
| **Track A** — Sequential | `<= 1` criterion met; single-domain or tightly coupled linear protocol. | Single focused drafting pass writing `04_candidate_protocol.md` + `04_evidence_manifest.md` directly. |
| **Track B1** — Deterministic `run_workflow` Fan-Out | 2 criteria met (or independent parallel sub-tasks with deterministic JSON aggregation and no inter-worker debate needed). | Execute `scripts/wf_stage4_fanout.py` via `run_workflow` with per-branch `try/except` isolation, then assemble `04_candidate_protocol.md` + `04_evidence_manifest.md`. |
| **Track B2** — Native `swarm` | All 3 criteria met (`>= 3` orthogonal domains requiring peer cross-checking). | Follow `references/swarm_channel_playbook.md`: cold-start workers (no `fork`), channel isolation (`#lit`, `#sop`, `#controls`, `#stats`, quiet `main`), 1:2-4 read-only `cross-checker`. **Stage 5 Judge NEVER joins the swarm.** |

**Selected Execution Track:** `Track A` | `Track B1` | `Track B2` *(Keep exactly ONE track above and delete the other two before Gate 3 sign-off.)*  
**Triage Justification:** `<1-2 concise sentences justifying the selected track>`

---

## Gate 3 Verification Checklist

- [ ] `gate_guard.py audit-stage --run-dir <run_dir> --stage 3 --json` passes (contract SHA-256 intact, valid triage track present, evidence tags properly formatted).
- [ ] User approves the blueprint, Pilot Go/No-Go gates, and selected Stage 4 track (`Track A` / `Track B1` / `Track B2`).
