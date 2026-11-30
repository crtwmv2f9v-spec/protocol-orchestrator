# 01_risk_ledger.md — Stage 1 Red-Team Risk Ledger

**Status:** DRAFT (Pending Gate 1 Human Review)  
**Problem Seed:** `00_problem_seed.md`  
**Red-Team Lenses Executed:** Mechanistic & Premise Skeptic | Experimental Artifact & Confounder Hunter | Feasibility & FMEA Analyst

> **STAGE 1 ANTI-ANCHORING RULE (DO NOT VIOLATE):** This document identifies failure modes, confounders, bottlenecks, and unknowns **ONLY**. Do **NOT** propose step-by-step experimental procedures, reagent recipes, or locked parameter values here. Solution architecture begins only after Gate 2 contract freeze.

---

## 1. Premise & Mechanistic Vulnerabilities

| Risk ID | Hidden Assumption / Claim | Mechanistic Failure Mode or Alternative Explanation | Severity | Evidence Status |
| :--- | :--- | :--- | :--- | :--- |
| RM-1 | `<Unverified biological, chemical, or physical premise>` | `<How the observed signal could arise from an unrelated mechanism or fail entirely>` | CRITICAL / HIGH / MEDIUM | Unverified / Partial |
| RM-2 | `<Target validity or model fidelity assumption>` | `<Why the chosen model/substrate may not generalize to the target hypothesis>` | CRITICAL / HIGH / MEDIUM | Unverified / Partial |

---

## 2. Experimental Artifacts & Confounders

| Risk ID | Confounder / Artifact Source | False-Positive or False-Negative Mechanism | Diagnostic Control Needed (Conceptual Only) |
| :--- | :--- | :--- | :--- |
| RA-1 | `<Batch, thermal, drift, vehicle, or instrument artifact>` | `<How the artifact mimics or masks the claimed effect>` | `<Required control class, e.g., matched vehicle / sham / blank / drift reference>` |
| RA-2 | `<Selection, order, or observer bias>` | `<How unblinded handling or fixed run order distorts variance or mean>` | `<Randomization / blinding / counterbalancing requirement>` |

---

## 3. Feasibility Bottlenecks & FMEA Failure Modes

| FMEA ID | Bottleneck / Failure Mode | Severity (1-5) | Occurrence (1-5) | Detection Difficulty (1-5) | RPN | Early Kill / Abort Signal |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| RF-1 | `<Equipment throughput, reagent stability, or sample scarcity bottleneck>` | 5 | 4 | 3 | 60 | `<Observable condition that invalidates a run before full investment>` |
| RF-2 | `<Single-point-of-failure step or irreversible sample loss risk>` | 4 | 3 | 4 | 48 | `<Pre-flight verification or check required before committing samples>` |

---

## 4. Critical Unknowns & Evidence Gaps

List parameters whose true values are currently unknown and MUST NOT be guessed with fake precision in later stages (candidates for `[LITERATURE-NEEDED]` or `[PILOT-NEEDED: <range>]` in `03_protocol_blueprint.md`).

| Unknown ID | Parameter / Quantity | Why Current Evidence Is Insufficient | Candidate Resolution Path |
| :--- | :--- | :--- | :--- |
| UK-1 | `<Concentration, timing, temperature, voltage, or sample-size variance>` | `<No verified labnote or primary literature locator available>` | Literature Lookup (`EV-ID`) or Pilot Range Sweep |
| UK-2 | `<Instrument detection floor or assay dynamic range>` | `<Vendor spec untested on this sample matrix>` | Pilot Calibration Gate |

---

## 5. Open Boundary Questions for Stage 2 (`/proto-grill`)

Orthogonal design trade-offs and hard lab constraints that the user MUST decide during Stage 2 before freezing `02_boundary_contract.md`:

1. **BQ-1 (`<Trade-off Axis 1>`):** `<Option A (e.g., higher sensitivity, lower throughput)>` vs. `<Option B (e.g., higher throughput, wider variance)>` — *What hard ceiling applies in your lab?*
2. **BQ-2 (`<Resource / Instrument Limit>`):** `<Exact available instruments, reagent grades, biosafety level, sample count ceiling, and timeline>` — *Which constraints are non-negotiable?*
3. **BQ-3 (`<Go/No-Go Threshold>`):** `<Minimum scientifically meaningful effect size, SNR, CV%, or statistical power>` — *What numerical threshold separates Go from Abort?*
4. **BQ-4 (`<Do-Not-Do Redlines>`):** `<Reagents, shortcuts, software tools, or analysis methods strictly forbidden>` — *Which exact terms belong on the Stage 2 blacklist?*

---

## Gate 1 Review Checklist

- [ ] `gate_guard.py audit-stage --run-dir <run_dir> --stage 1 --json` passes with zero premature-anchoring flags.
- [ ] User has reviewed all CRITICAL risks (`RM-*`, `RA-*`, `RF-*`) and confirmed readiness to enter Stage 2 (`/proto-grill`).
