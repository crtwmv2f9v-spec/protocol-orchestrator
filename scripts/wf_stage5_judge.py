#!/usr/bin/env python3
"""Stage 5 Cold-Start Read-Only VETO Judge workflow script.

Intended for execution via the ``run_workflow`` tool. Uses only standard
library modules plus documented workflow primitives (phase, agent, log, args).
NEVER calls trajectory() and NEVER reads Stage 4 swarm chat logs.

Expected ``args`` keys:
  - run_dir (str, required): Protocol run directory.
  - round (int, optional): 1-indexed review round (default: 1).
  - sci_target (str, optional): Target file/dir for sci_audit.py.
  - sci_checks (str, optional): Comma-separated checks for sci_audit.py (default: "all").
  - hygiene_target (str, optional): Dedicated root directory for full-tree `sci_audit.py --checks hygiene`.
  - blacklist_terms (list[str] | str, optional): Explicit forbidden terms forwarded via repeatable `--blacklist-term`.
  - zotero_lib (str, optional): Path to Zotero library.json for sci_audit.py.
  - strict_zotero (bool, optional): Pass --strict-zotero to sci_audit.py.
  - sci_exclude (str | list[str], optional): Exclude patterns for sci_audit.py.
  - scripts_dir (str, optional): Directory containing gate_guard.py & sci_audit.py.
"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


ALLOWLISTED_FILES: Tuple[str, ...] = (
    "02_boundary_contract.md",
    "01_risk_ledger.md",
    "04_candidate_protocol.md",
    "04_evidence_manifest.md",
)

VERDICT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "verdict",
        "round",
        "max_veto_cycles",
        "mechanical_audit_passed",
        "critical_count",
        "minor_count",
        "dimensions",
        "defects",
        "escalate_to_stage_2",
    ],
    "properties": {
        "verdict": {
            "type": "string",
            "enum": ["PASS", "CONDITIONAL_REVISE", "REJECT"],
        },
        "round": {
            "type": "integer",
            "minimum": 1,
        },
        "max_veto_cycles": {
            "type": "integer",
            "minimum": 1,
        },
        "mechanical_audit_passed": {
            "type": "boolean",
        },
        "critical_count": {
            "type": "integer",
            "minimum": 0,
        },
        "minor_count": {
            "type": "integer",
            "minimum": 0,
        },
        "dimensions": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "d1_hallucination",
                "d2_dual_artifacts",
                "d3_contract_compliance",
                "d4_bench_feasibility",
            ],
            "properties": {
                "d1_hallucination": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["status", "summary"],
                    "properties": {
                        "status": {"type": "string", "enum": ["PASS", "FAIL"]},
                        "summary": {"type": "string"},
                    },
                },
                "d2_dual_artifacts": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["status", "summary"],
                    "properties": {
                        "status": {"type": "string", "enum": ["PASS", "FAIL"]},
                        "summary": {"type": "string"},
                    },
                },
                "d3_contract_compliance": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["status", "summary"],
                    "properties": {
                        "status": {"type": "string", "enum": ["PASS", "FAIL"]},
                        "summary": {"type": "string"},
                    },
                },
                "d4_bench_feasibility": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["status", "summary"],
                    "properties": {
                        "status": {"type": "string", "enum": ["PASS", "FAIL"]},
                        "summary": {"type": "string"},
                    },
                },
            },
        },
        "defects": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "defect_id",
                    "dimension",
                    "severity",
                    "location",
                    "conflict",
                    "minimal_fix",
                ],
                "properties": {
                    "defect_id": {"type": "string"},
                    "dimension": {"type": "string"},
                    "severity": {"type": "string", "enum": ["CRITICAL", "MINOR"]},
                    "location": {"type": "string"},
                    "conflict": {"type": "string"},
                    "minimal_fix": {"type": "string"},
                },
            },
        },
        "escalate_to_stage_2": {
            "type": "boolean",
        },
    },
}


def _resolve_scripts_dir(wf_args: Dict[str, Any]) -> Path:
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
    raise FileNotFoundError(
        "Unable to locate gate_guard.py. Pass args['scripts_dir'] pointing to the plugin scripts/ directory."
    )


def _run_json_cmd(cmd: List[str]) -> Tuple[int, Dict[str, Any]]:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    try:
        parsed = json.loads(proc.stdout)
        if not isinstance(parsed, dict):
            parsed = {"raw_output": parsed}
    except json.JSONDecodeError:
        parsed = {
            "ok": False,
            "passed": False,
            "critical_count": 1 if proc.returncode != 0 else 0,
            "raw_stdout": proc.stdout,
            "raw_stderr": proc.stderr,
        }
    return proc.returncode, parsed


def _md_cell(val: Any) -> str:
    return str(val if val is not None else "").replace("\n", " ").replace("|", "\\|").strip()


def _render_verdict_md(
    enforced: Dict[str, Any],
    check_res: Dict[str, Any],
    lock_res: Dict[str, Any],
    stage4_res: Dict[str, Any],
    sci_res: Optional[Dict[str, Any]],
    hygiene_res: Optional[Dict[str, Any]] = None,
) -> str:
    verdict = enforced["verdict"]
    lines: List[str] = [
        "# 05_judge_verdict.md — Stage 5 Cold-Start VETO Judge Verdict",
        "",
        f"**Final Verdict:** `{verdict}`",
        f"**Review Round:** `{enforced['round']} / {enforced['max_veto_cycles']}`",
        f"**Mechanical Audit Passed:** `{enforced['mechanical_audit_passed']}`",
        f"**Defects:** `critical_count = {enforced['critical_count']}`, `minor_count = {enforced['minor_count']}`",
        f"**Escalate to Stage 2 (`/proto-grill`):** `{enforced['escalate_to_stage_2']}`",
        "",
    ]
    if check_res.get("overridden"):
        lines.extend(
            [
                "> **MECHANICAL OVERRIDE APPLIED:** Raw Judge verdict "
                f"`{check_res.get('raw_verdict')}` was overridden to `{verdict}`.",
                "> Reasons: " + "; ".join(check_res.get("override_reasons", [])),
                "",
            ]
        )

    lines.extend(
        [
            "---",
            "",
            "## 1. Deterministic Mechanical Audit Summary",
            "",
            f"- **Contract SHA-256 Lock (`verify-lock`):** `{lock_res.get('code', 'UNKNOWN')}` (passed={lock_res.get('passed', False)})",
            f"- **Stage 4 Mechanical Audit (`audit-stage --stage 4`):** passed=`{stage4_res.get('passed', False)}`, "
            f"critical=`{stage4_res.get('critical_count', 0)}`, minor=`{stage4_res.get('minor_count', 0)}`",
        ]
    )
    if sci_res is not None:
        lines.append(
            f"- **Scientific Audit (`sci_audit.py`):** passed=`{sci_res.get('passed', False)}`, "
            f"critical=`{sci_res.get('critical_count', 0)}`, minor=`{sci_res.get('minor_count', 0)}`, "
            f"checks=`{','.join(sci_res.get('checks_run', []))}`, "
            f"files_scanned=`{sci_res.get('files_scanned', 0)}`"
        )
    else:
        lines.append("- **Scientific Audit (`sci_audit.py`):** Not requested (`sci_target` omitted)")
    if hygiene_res is not None:
        lines.append(
            f"- **Full-Root Hygiene Audit (`sci_audit.py --checks hygiene`):** passed=`{hygiene_res.get('passed', False)}`, "
            f"critical=`{hygiene_res.get('critical_count', 0)}`, minor=`{hygiene_res.get('minor_count', 0)}`, "
            f"target=`{hygiene_res.get('target', '')}`, files_scanned=`{hygiene_res.get('files_scanned', 0)}`"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 2. Four-Dimension Judge Evaluation",
            "",
            "| Dimension | Status | Summary |",
            "| :--- | :---: | :--- |",
        ]
    )
    dims = enforced.get("dimensions", {})
    for key in (
        "d1_hallucination",
        "d2_dual_artifacts",
        "d3_contract_compliance",
        "d4_bench_feasibility",
    ):
        d_obj = dims.get(key, {})
        lines.append(
            f"| `{key}` | **{d_obj.get('status', 'FAIL')}** | {_md_cell(d_obj.get('summary', ''))} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Itemized Defects",
            "",
        ]
    )
    defects = enforced.get("defects", [])
    if not defects:
        lines.append("No defects reported.")
    else:
        lines.extend(
            [
                "| Defect ID | Dimension | Severity | Location | Conflict | Minimal Fix |",
                "| :--- | :--- | :---: | :--- | :--- | :--- |",
            ]
        )
        for d in defects:
            lines.append(
                f"| {_md_cell(d.get('defect_id'))} | `{_md_cell(d.get('dimension'))}` | "
                f"**{_md_cell(d.get('severity'))}** | {_md_cell(d.get('location'))} | "
                f"{_md_cell(d.get('conflict'))} | {_md_cell(d.get('minimal_fix'))} |"
            )

    lines.extend(["", "---", "", "## 4. Routing Next Step", ""])
    if verdict == "PASS":
        lines.append(
            "Gate 5 **PASSED**. Coordinator may freeze `FINAL_protocol.md` with printable bench checklist and Pilot Go/No-Go gate table."
        )
    elif verdict == "CONDITIONAL_REVISE":
        lines.append(
            "Gate 5 returned **CONDITIONAL_REVISE**. Perform surgical remediation of the itemized defects above in Stage 4, then re-run Stage 5 with `round = "
            + str(int(enforced["round"]) + 1)
            + "`."
        )
    else:
        lines.append(
            "Gate 5 returned **REJECT** (`escalate_to_stage_2 = true`). Stop patching Stage 4; escalate back to Stage 2 (`/proto-grill`) to renegotiate boundaries and re-lock `02_boundary_contract.md`."
        )
    lines.append("")
    return "\n".join(lines)


phase("Stage 5: Mechanical Gate & Scientific Audits")
if "run_dir" not in args or not str(args["run_dir"]).strip():
    raise ValueError("Missing required workflow arg: args['run_dir']")

run_dir = Path(str(args["run_dir"])).expanduser().resolve()
review_round = int(args.get("round", 1))
if review_round < 1:
    raise ValueError(f"args['round'] must be >= 1 (got {review_round})")

scripts_dir = _resolve_scripts_dir(args)
gate_guard = scripts_dir / "gate_guard.py"
sci_audit_script = scripts_dir / "sci_audit.py"

raw_bl = args.get("blacklist_terms")
extra_blacklist_terms: List[str] = []
if isinstance(raw_bl, str) and raw_bl.strip():
    extra_blacklist_terms = [t.strip() for t in raw_bl.split(",") if t.strip()]
elif isinstance(raw_bl, list):
    extra_blacklist_terms = [str(t).strip() for t in raw_bl if str(t).strip()]

blacklist_cli_flags: List[str] = []
for term in extra_blacklist_terms:
    blacklist_cli_flags.extend(["--blacklist-term", term])

lock_rc, lock_res = _run_json_cmd(
    [sys.executable, str(gate_guard), "verify-lock", "--run-dir", str(run_dir)]
)
stage4_rc, stage4_res = _run_json_cmd(
    [sys.executable, str(gate_guard), "audit-stage", "--run-dir", str(run_dir), "--stage", "4", "--json"]
    + blacklist_cli_flags
)

sci_res: Optional[Dict[str, Any]] = None
sci_rc = 0
sci_target = args.get("sci_target")
if sci_target and str(sci_target).strip():
    sci_checks = str(args.get("sci_checks") or "all")
    sci_cmd = [
        sys.executable,
        str(sci_audit_script),
        "--target",
        str(sci_target),
        "--checks",
        sci_checks,
        "--json",
    ]
    if args.get("zotero_lib"):
        sci_cmd.extend(["--zotero-lib", str(args["zotero_lib"])])
    if args.get("strict_zotero"):
        sci_cmd.append("--strict-zotero")
    sci_exclude = args.get("sci_exclude")
    if isinstance(sci_exclude, str) and sci_exclude.strip():
        sci_cmd.extend(["--exclude", sci_exclude.strip()])
    elif isinstance(sci_exclude, list):
        for pat in sci_exclude:
            if str(pat).strip():
                sci_cmd.extend(["--exclude", str(pat).strip()])
    sci_rc, sci_res = _run_json_cmd(sci_cmd)

hygiene_res: Optional[Dict[str, Any]] = None
hygiene_rc = 0
hygiene_target = args.get("hygiene_target")
if hygiene_target and str(hygiene_target).strip():
    hygiene_cmd = [
        sys.executable,
        str(sci_audit_script),
        "--target",
        str(hygiene_target),
        "--checks",
        "hygiene",
        "--json",
    ]
    hygiene_rc, hygiene_res = _run_json_cmd(hygiene_cmd)

max_veto_cycles = int(lock_res.get("max_veto_cycles", 2))
overall_mech_passed = (
    (lock_rc == 0)
    and (stage4_rc == 0)
    and (stage4_res.get("critical_count", 1) == 0)
    and (sci_res is None or (sci_rc == 0 and sci_res.get("critical_count", 1) == 0))
    and (hygiene_res is None or (hygiene_rc == 0 and hygiene_res.get("critical_count", 1) == 0))
)
log(
    f"Mechanical pre-audit: verify-lock={lock_rc}, stage4={stage4_rc}, "
    f"sci_audit={sci_rc if sci_res is not None else 'skipped'}, "
    f"hygiene_audit={hygiene_rc if hygiene_res is not None else 'skipped'}, "
    f"passed={overall_mech_passed}"
)


phase("Stage 5: Load 4 Allowlisted SSOT Artifacts Verbatim")
allowlisted_contents: Dict[str, str] = {}
for fname in ALLOWLISTED_FILES:
    fpath = run_dir / fname
    if fpath.is_file():
        allowlisted_contents[fname] = fpath.read_text(encoding="utf-8", errors="replace")
    else:
        allowlisted_contents[fname] = f"[MISSING REQUIRED FILE: {fname}]"
log(f"Loaded ONLY the {len(ALLOWLISTED_FILES)} allowlisted SSOT files verbatim.")


phase("Stage 5: Cold-Start Read-Only VETO Judge Evaluation")
mech_bundle = {
    "verify_lock": lock_res,
    "stage4_audit": stage4_res,
    "sci_audit": sci_res,
    "hygiene_audit": hygiene_res,
    "overall_mechanical_audit_passed": overall_mech_passed,
}

judge_prompt = (
    "You are the cold-start, strictly READ-ONLY Stage 5 VETO Judge.\n"
    "You have ZERO access to Stage 4 build discussions, swarm chat logs, or prior conversation history.\n"
    "DO NOT edit, create, or delete any file. Audit strictly against the 4 allowlisted verbatim files "
    "and the deterministic mechanical audit JSON provided below.\n\n"
    "VERDICT RULES (NON-NEGOTIABLE):\n"
    f"- Current round: {review_round}; Hard cap max_veto_cycles: {max_veto_cycles}.\n"
    f"- mechanical_audit_passed MUST be `{str(overall_mech_passed).lower()}`.\n"
    "- PASS is permitted ONLY if mechanical_audit_passed == true AND critical_count == 0 AND minor_count <= 2 "
    "AND all 4 dimensions have status == 'PASS'.\n"
    "- If not PASS and round < max_veto_cycles -> verdict = 'CONDITIONAL_REVISE', escalate_to_stage_2 = false.\n"
    "- If not PASS and round >= max_veto_cycles -> verdict = 'REJECT', escalate_to_stage_2 = true.\n"
    "- Evaluate all 4 mandatory dimensions:\n"
    "  1. d1_hallucination: evidence grounding, [VERIFIED: EV-xxx] locator validity, zero [LITERATURE-NEEDED], zero fake precision.\n"
    "  2. d2_dual_artifacts: controls, anti-artifact redlines, zero Do-Not-Do blacklist leaks, sci_audit compliance.\n"
    "  3. d3_contract_compliance: strict compliance with frozen 02_boundary_contract.md Hard Constraints, Acceptance Criteria, and 01_risk_ledger.md mitigations.\n"
    "  4. d4_bench_feasibility: concrete executability, interface/CLI/schema accuracy, realistic bounds, clear Pilot Go/No-Go gates.\n"
    "- Every defect MUST specify exact location, exact conflict, and smallest surgical minimal_fix.\n"
    "- ANTI-DEFENSIVE CALIBRATION (CRITICAL FOR VETO SAFETY):\n"
    "  * Because gate_guard automatically vetoes PASS whenever minor_count > 2, NEVER inflate stylistic preferences, "
    "defensive caveats, or optional nice-to-have suggestions into MINOR defects inside defects[].\n"
    "  * Record a MINOR defect ONLY when there is a verifiable, concrete conflict with the 4 allowlisted SSOT files "
    "or an unambiguous bench-execution ambiguity.\n"
    "  * Contradiction != omission: Do NOT penalize 04_candidate_protocol.md for omitting background commentary from "
    "01_risk_ledger.md unless a required mitigation, hard constraint, or acceptance criterion is violated or missing.\n"
    "  * Clean PASS permission: When mechanical_audit_passed == true and all 4 dimensions satisfy the locked contract "
    "with zero real defects, return verdict='PASS' with critical_count=0, minor_count=0, and defects=[].\n"
    "  * Zero duplication: Do NOT duplicate mechanical findings already reported in the deterministic mechanical audit JSON.\n"
    "- Return your structured JSON verdict via finish.\n\n"
    "## Deterministic Mechanical Audit JSON\n\n"
    f"```json\n{json.dumps(mech_bundle, indent=2, ensure_ascii=False)}\n```\n\n"
    "## Allowlisted File 1: 02_boundary_contract.md\n\n"
    f"{allowlisted_contents['02_boundary_contract.md']}\n\n"
    "## Allowlisted File 2: 01_risk_ledger.md\n\n"
    f"{allowlisted_contents['01_risk_ledger.md']}\n\n"
    "## Allowlisted File 3: 04_candidate_protocol.md\n\n"
    f"{allowlisted_contents['04_candidate_protocol.md']}\n\n"
    "## Allowlisted File 4: 04_evidence_manifest.md\n\n"
    f"{allowlisted_contents['04_evidence_manifest.md']}\n"
)

raw_verdict = await agent(
    judge_prompt,
    schema=VERDICT_SCHEMA,
    role="Stage 5 Cold-Start VETO Judge",
    type_name="research",
)

# Mechanically fold sci_audit CRITICAL findings and overall_mech_passed before gate_guard check-verdict.
prepared_verdict = dict(raw_verdict)
prepared_verdict["round"] = review_round
prepared_verdict["max_veto_cycles"] = max_veto_cycles
prepared_verdict["mechanical_audit_passed"] = bool(raw_verdict.get("mechanical_audit_passed")) and overall_mech_passed

defects_list = list(prepared_verdict.get("defects", []))
for label, audit_obj in (("SCI", sci_res), ("HYG", hygiene_res)):
    if audit_obj is not None and audit_obj.get("critical_count", 0) > 0:
        existing_ids = {str(d.get("defect_id", "")) for d in defects_list}
        for finding in audit_obj.get("findings", []):
            if finding.get("severity") != "CRITICAL":
                continue
            fid = f"MECH-{label}-{finding.get('id', 'AUD')}"
            if fid not in existing_ids:
                defects_list.append(
                    {
                        "defect_id": fid,
                        "dimension": "d2_dual_artifacts",
                        "severity": "CRITICAL",
                        "location": str(finding.get("location", "audit_target")),
                        "conflict": f"sci_audit.py ({finding.get('check')}/{finding.get('code')}): {finding.get('message')}",
                        "minimal_fix": "Resolve the reported deterministic sci_audit.py CRITICAL finding and re-run audit.",
                    }
                )
        prepared_verdict["defects"] = defects_list
        prepared_verdict["critical_count"] = max(
            int(prepared_verdict.get("critical_count", 0)),
            sum(1 for d in defects_list if d.get("severity") == "CRITICAL"),
        )


phase("Stage 5: Mechanical Override & Verdict Emission")
verdict_json_path = run_dir / "05_judge_verdict.json"
verdict_json_path.write_text(
    json.dumps(prepared_verdict, indent=2, ensure_ascii=False) + "\n",
    encoding="utf-8",
)

check_rc, check_res = _run_json_cmd(
    [
        sys.executable,
        str(gate_guard),
        "check-verdict",
        "--run-dir",
        str(run_dir),
        "--verdict-json",
        str(verdict_json_path),
        "--bump-round",
    ]
    + blacklist_cli_flags
)

enforced_verdict = check_res.get("enforced_verdict") or prepared_verdict
verdict_json_path.write_text(
    json.dumps(enforced_verdict, indent=2, ensure_ascii=False) + "\n",
    encoding="utf-8",
)

verdict_md_path = run_dir / "05_judge_verdict.md"
verdict_md_path.write_text(
    _render_verdict_md(enforced_verdict, check_res, lock_res, stage4_res, sci_res, hygiene_res),
    encoding="utf-8",
)

log(
    f"Final enforced verdict={enforced_verdict.get('verdict')} "
    f"(round={enforced_verdict.get('round')}/{enforced_verdict.get('max_veto_cycles')}, "
    f"critical={enforced_verdict.get('critical_count')}, minor={enforced_verdict.get('minor_count')}, "
    f"overridden={check_res.get('overridden', False)}, check_rc={check_rc})"
)

final_report = {
    "verdict": enforced_verdict.get("verdict"),
    "round": enforced_verdict.get("round"),
    "max_veto_cycles": enforced_verdict.get("max_veto_cycles"),
    "mechanical_audit_passed": enforced_verdict.get("mechanical_audit_passed"),
    "critical_count": enforced_verdict.get("critical_count"),
    "minor_count": enforced_verdict.get("minor_count"),
    "escalate_to_stage_2": enforced_verdict.get("escalate_to_stage_2"),
    "overridden": bool(check_res.get("overridden", False)),
    "override_reasons": check_res.get("override_reasons", []),
    "verdict_json_path": str(verdict_json_path),
    "verdict_md_path": str(verdict_md_path),
    "enforced_verdict": enforced_verdict,
}
print(json.dumps(final_report, indent=2, ensure_ascii=False))
