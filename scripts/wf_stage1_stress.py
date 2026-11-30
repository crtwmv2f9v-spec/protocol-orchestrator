#!/usr/bin/env python3
"""Stage 1 Cold-Start 3-Lens Red-Team Stress Test workflow script.

Intended for execution via the ``run_workflow`` tool. Uses only standard
library modules plus documented workflow primitives (phase, agent, parallel,
log, args).

Expected ``args`` keys:
  - run_dir (str, required): Protocol run directory.
  - seed_path (str, optional): Path to 00_problem_seed.md (defaults to <run_dir>/00_problem_seed.md).
  - fact_paths (list[str], optional): Additional verified local fact file paths.
  - scripts_dir (str, optional): Directory containing gate_guard.py (auto-resolved from __file__).
"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


def _resolve_scripts_dir(wf_args: Dict[str, Any]) -> Optional[Path]:
    explicit = wf_args.get("scripts_dir")
    if explicit:
        candidate = Path(str(explicit)).expanduser().resolve()
        if (candidate / "gate_guard.py").is_file():
            return candidate
    file_attr = globals().get("__file__")
    if file_attr:
        candidate = Path(str(file_attr)).resolve().parent
        if (candidate / "gate_guard.py").is_file():
            return candidate
    cwd_candidate = Path.cwd() / "scripts"
    if (cwd_candidate / "gate_guard.py").is_file():
        return cwd_candidate
    return None


def _read_bounded(path: Path, max_chars: int = 24000) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    if len(text) > max_chars:
        return text[:max_chars] + f"\n\n[TRUNCATED: {len(text) - max_chars} chars omitted]"
    return text


def _md_cell(value: Any) -> str:
    return str(value if value is not None else "").replace("\n", " ").replace("|", "\\|").strip()


def _render_risk_ledger(seed_name: str, synthesis: Dict[str, Any], lens_statuses: List[str]) -> str:
    lines: List[str] = [
        "# 01_risk_ledger.md — Stage 1 Red-Team Risk Ledger",
        "",
        "**Status:** DRAFT (Pending Gate 1 Human Review)",
        f"**Problem Seed:** `{seed_name}`",
        "**Red-Team Lenses Executed:** " + " | ".join(lens_statuses),
        "",
        "> **STAGE 1 ANTI-ANCHORING RULE (DO NOT VIOLATE):** This document identifies failure modes, "
        "confounders, bottlenecks, and unknowns **ONLY**. Do **NOT** propose step-by-step experimental "
        "procedures, reagent recipes, or locked parameter values here. Solution architecture begins only "
        "after Gate 2 contract freeze.",
        "",
        "---",
        "",
        "## 1. Premise & Mechanistic Vulnerabilities",
        "",
        "| Risk ID | Hidden Assumption / Claim | Mechanistic Failure Mode or Alternative Explanation | Severity | Evidence Status |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for item in synthesis.get("premise_risks", []):
        lines.append(
            f"| {_md_cell(item.get('risk_id'))} | {_md_cell(item.get('assumption'))} | "
            f"{_md_cell(item.get('failure_mode'))} | {_md_cell(item.get('severity'))} | "
            f"{_md_cell(item.get('evidence_status'))} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 2. Experimental Artifacts & Confounders",
            "",
            "| Risk ID | Confounder / Artifact Source | False-Positive or False-Negative Mechanism | Diagnostic Control Needed (Conceptual Only) |",
            "| :--- | :--- | :--- | :--- |",
        ]
    )
    for item in synthesis.get("artifact_confounders", []):
        lines.append(
            f"| {_md_cell(item.get('risk_id'))} | {_md_cell(item.get('source'))} | "
            f"{_md_cell(item.get('mechanism'))} | {_md_cell(item.get('diagnostic_control'))} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Feasibility Bottlenecks & FMEA Failure Modes",
            "",
            "| FMEA ID | Bottleneck / Failure Mode | Severity (1-5) | Occurrence (1-5) | Detection Difficulty (1-5) | RPN | Early Kill / Abort Signal |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :--- |",
        ]
    )
    for item in synthesis.get("fmea_bottlenecks", []):
        sev = int(item.get("severity", 3))
        occ = int(item.get("occurrence", 3))
        det = int(item.get("detection", 3))
        rpn = int(item.get("rpn", sev * occ * det))
        lines.append(
            f"| {_md_cell(item.get('fmea_id'))} | {_md_cell(item.get('failure_mode'))} | "
            f"{sev} | {occ} | {det} | {rpn} | {_md_cell(item.get('kill_signal'))} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Critical Unknowns & Evidence Gaps",
            "",
            "| Unknown ID | Parameter / Quantity | Why Current Evidence Is Insufficient | Candidate Resolution Path |",
            "| :--- | :--- | :--- | :--- |",
        ]
    )
    for item in synthesis.get("critical_unknowns", []):
        lines.append(
            f"| {_md_cell(item.get('unknown_id'))} | {_md_cell(item.get('parameter'))} | "
            f"{_md_cell(item.get('gap_reason'))} | {_md_cell(item.get('resolution_path'))} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 5. Open Boundary Questions for Stage 2 (`/proto-grill`)",
            "",
        ]
    )
    for idx, q in enumerate(synthesis.get("boundary_questions", []), start=1):
        lines.append(
            f"{idx}. **{_md_cell(q.get('question_id'))} ({_md_cell(q.get('axis'))}):** "
            f"{_md_cell(q.get('tradeoff_prompt'))}"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## Gate 1 Review Checklist",
            "",
            "- [ ] `gate_guard.py audit-stage --run-dir <run_dir> --stage 1 --json` passes with zero premature-anchoring flags.",
            "- [ ] User has reviewed all CRITICAL risks (`RM-*`, `RA-*`, `RF-*`) and confirmed readiness to enter Stage 2 (`/proto-grill`).",
            "",
        ]
    )
    return "\n".join(lines)


LENS_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["lens", "status", "findings", "unknowns", "boundary_questions"],
    "properties": {
        "lens": {"type": "string"},
        "status": {"type": "string", "enum": ["OK", "ERROR"]},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "category", "title", "mechanism", "severity", "control_or_signal"],
                "properties": {
                    "id": {"type": "string"},
                    "category": {"type": "string", "enum": ["PREMISE", "ARTIFACT", "FMEA"]},
                    "title": {"type": "string"},
                    "mechanism": {"type": "string"},
                    "severity": {"type": "string", "enum": ["CRITICAL", "HIGH", "MEDIUM"]},
                    "control_or_signal": {"type": "string"},
                },
            },
        },
        "unknowns": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["parameter", "gap_reason", "resolution_path"],
                "properties": {
                    "parameter": {"type": "string"},
                    "gap_reason": {"type": "string"},
                    "resolution_path": {"type": "string"},
                },
            },
        },
        "boundary_questions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["axis", "tradeoff_prompt"],
                "properties": {
                    "axis": {"type": "string"},
                    "tradeoff_prompt": {"type": "string"},
                },
            },
        },
    },
}

LEDGER_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "premise_risks",
        "artifact_confounders",
        "fmea_bottlenecks",
        "critical_unknowns",
        "boundary_questions",
    ],
    "properties": {
        "premise_risks": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["risk_id", "assumption", "failure_mode", "severity", "evidence_status"],
                "properties": {
                    "risk_id": {"type": "string"},
                    "assumption": {"type": "string"},
                    "failure_mode": {"type": "string"},
                    "severity": {"type": "string", "enum": ["CRITICAL", "HIGH", "MEDIUM"]},
                    "evidence_status": {"type": "string"},
                },
            },
        },
        "artifact_confounders": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["risk_id", "source", "mechanism", "diagnostic_control"],
                "properties": {
                    "risk_id": {"type": "string"},
                    "source": {"type": "string"},
                    "mechanism": {"type": "string"},
                    "diagnostic_control": {"type": "string"},
                },
            },
        },
        "fmea_bottlenecks": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "fmea_id",
                    "failure_mode",
                    "severity",
                    "occurrence",
                    "detection",
                    "rpn",
                    "kill_signal",
                ],
                "properties": {
                    "fmea_id": {"type": "string"},
                    "failure_mode": {"type": "string"},
                    "severity": {"type": "integer", "minimum": 1, "maximum": 5},
                    "occurrence": {"type": "integer", "minimum": 1, "maximum": 5},
                    "detection": {"type": "integer", "minimum": 1, "maximum": 5},
                    "rpn": {"type": "integer", "minimum": 1, "maximum": 125},
                    "kill_signal": {"type": "string"},
                },
            },
        },
        "critical_unknowns": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["unknown_id", "parameter", "gap_reason", "resolution_path"],
                "properties": {
                    "unknown_id": {"type": "string"},
                    "parameter": {"type": "string"},
                    "gap_reason": {"type": "string"},
                    "resolution_path": {"type": "string"},
                },
            },
        },
        "boundary_questions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["question_id", "axis", "tradeoff_prompt"],
                "properties": {
                    "question_id": {"type": "string"},
                    "axis": {"type": "string"},
                    "tradeoff_prompt": {"type": "string"},
                },
            },
        },
    },
}

LENSES: List[Dict[str, str]] = [
    {
        "role": "Mechanistic & Premise Skeptic",
        "category": "PREMISE",
        "mission": (
            "Attack hidden mechanistic, biological, chemical, physical, or architectural premises. "
            "Identify alternative explanations, model-fidelity gaps, and unverified foundational claims."
        ),
    },
    {
        "role": "Experimental Artifact & Confounder Hunter",
        "category": "ARTIFACT",
        "mission": (
            "Hunt measurement artifacts, drift, crosstalk, batch effects, vehicle/sham confounders, "
            "selection/order bias, dual-artifact contamination, and false-positive/false-negative traps."
        ),
    },
    {
        "role": "Feasibility & FMEA Analyst",
        "category": "FMEA",
        "mission": (
            "Perform Failure Modes and Effects Analysis (FMEA): expose throughput bottlenecks, "
            "instrument/reagent ceilings, irreversible single-point failures, safety/hygiene redlines, "
            "and early kill/abort signals."
        ),
    },
]


phase("Stage 1: Load Problem Seed & Local Facts")
if "run_dir" not in args or not str(args["run_dir"]).strip():
    raise ValueError("Missing required workflow arg: args['run_dir']")

run_dir = Path(str(args["run_dir"])).expanduser().resolve()
run_dir.mkdir(parents=True, exist_ok=True)

seed_path = (
    Path(str(args["seed_path"])).expanduser().resolve()
    if args.get("seed_path")
    else (run_dir / "00_problem_seed.md")
)
if not seed_path.is_file():
    raise FileNotFoundError(f"Problem seed file not found: {seed_path}")

seed_text = _read_bounded(seed_path)
fact_blocks: List[str] = []
for raw_fp in args.get("fact_paths") or []:
    fp = Path(str(raw_fp)).expanduser().resolve()
    if fp.is_file():
        fact_blocks.append(f"### Verified Local Fact File: {fp.name}\n\n{_read_bounded(fp, 16000)}")
    else:
        log(f"[WARN] Skipped missing fact_path: {fp}")

facts_section = "\n\n---\n\n".join(fact_blocks) if fact_blocks else "(None provided)"
log(f"Loaded seed ({seed_path.name}) and {len(fact_blocks)} local fact file(s).")


phase("Stage 1: Parallel Red-Team Stress Test (3 Lenses)")


async def _run_lens(lens: Dict[str, str]) -> Dict[str, Any]:
    prompt = (
        f"You are the cold-start '{lens['role']}' in Stage 1 Red-Team Stress Testing.\n"
        f"Mission: {lens['mission']}\n\n"
        "HARD ANTI-ANCHORING RULE (DO NOT VIOLATE):\n"
        "- Identify failure modes, confounders, bottlenecks, critical unknowns, and Gate 2 trade-off questions ONLY.\n"
        "- STRICTLY FORBIDDEN: Do NOT propose step-by-step experimental protocols, reagent recipes, SOPs, "
        "or locked parameter numbers.\n"
        "- Output valid JSON matching the schema via finish.\n\n"
        f"## Problem Seed ({seed_path.name})\n\n{seed_text}\n\n"
        f"## Verified Local Fact Context\n\n{facts_section}\n"
    )
    try:
        res = await agent(
            prompt,
            schema=LENS_SCHEMA,
            role=lens["role"],
            type_name="research",
        )
        return res
    except Exception as exc:
        log(f"[ERROR] Lens '{lens['role']}' failed cleanly without cancelling siblings: {exc}")
        return {
            "lens": lens["role"],
            "status": "ERROR",
            "error": str(exc),
            "findings": [],
            "unknowns": [],
            "boundary_questions": [],
        }


lens_results = await parallel(LENSES, _run_lens)
ok_lenses = [r for r in lens_results if r.get("status") == "OK"]
log(f"Completed {len(ok_lenses)}/{len(LENSES)} red-team lenses successfully.")
if not ok_lenses:
    raise RuntimeError("All 3 Stage 1 red-team lenses failed; cannot synthesize 01_risk_ledger.md.")


phase("Stage 1: Synthesize 01_risk_ledger.md")
synth_prompt = (
    "You are the cold-start Stage 1 Risk Ledger Synthesizer.\n"
    "Deduplicate and merge the 3 independent red-team lens outputs below into a single crisp structured "
    "Risk Ledger JSON matching the schema.\n\n"
    "HARD RULES:\n"
    "- Populate ALL 5 arrays with concrete, non-generic items (IDs: RM-1.., RA-1.., RF-1.., UK-1.., BQ-1..).\n"
    "- Compute RPN = severity * occurrence * detection for every FMEA row.\n"
    "- ZERO step-by-step procedures, recipes, or locked protocol parameters (anti-anchoring redline).\n"
    "- Every boundary question (BQ-*) must frame orthogonal trade-offs for the human to decide in Stage 2.\n\n"
    f"## Problem Seed ({seed_path.name})\n\n{seed_text}\n\n"
    "## Red-Team Lens JSON Outputs\n\n"
    f"```json\n{json.dumps(lens_results, indent=2, ensure_ascii=False)}\n```\n"
)

synthesis = await agent(
    synth_prompt,
    schema=LEDGER_SCHEMA,
    role="Stage 1 Risk Ledger Synthesizer",
    type_name="research",
)

lens_status_labels = [
    f"{r.get('lens', 'Lens')} ({r.get('status', 'UNKNOWN')})" for r in lens_results
]
ledger_md = _render_risk_ledger(seed_path.name, synthesis, lens_status_labels)
ledger_path = run_dir / "01_risk_ledger.md"
ledger_path.write_text(ledger_md, encoding="utf-8")
log(f"Wrote {ledger_path}")

stage1_audit: Optional[Dict[str, Any]] = None
scripts_dir = _resolve_scripts_dir(args)
if scripts_dir is not None:
    proc = subprocess.run(
        [
            sys.executable,
            str(scripts_dir / "gate_guard.py"),
            "audit-stage",
            "--run-dir",
            str(run_dir),
            "--stage",
            "1",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        stage1_audit = json.loads(proc.stdout)
    except json.JSONDecodeError:
        stage1_audit = {"passed": False, "raw_stdout": proc.stdout, "raw_stderr": proc.stderr}
    log(f"gate_guard audit-stage --stage 1 passed={stage1_audit.get('passed')}")

summary = {
    "status": "OK",
    "run_dir": str(run_dir),
    "risk_ledger_path": str(ledger_path),
    "lenses_succeeded": len(ok_lenses),
    "lenses_total": len(LENSES),
    "counts": {
        "premise_risks": len(synthesis.get("premise_risks", [])),
        "artifact_confounders": len(synthesis.get("artifact_confounders", [])),
        "fmea_bottlenecks": len(synthesis.get("fmea_bottlenecks", [])),
        "critical_unknowns": len(synthesis.get("critical_unknowns", [])),
        "boundary_questions": len(synthesis.get("boundary_questions", [])),
    },
    "stage1_audit": stage1_audit,
}
print(json.dumps(summary, indent=2, ensure_ascii=False))
