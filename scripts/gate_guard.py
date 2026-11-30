#!/usr/bin/env python3
"""Deterministic gate, contract-lock, evidence-tag, and verdict validator.

Pure Python 3.8+ standard library implementation. Resolves its own location
dynamically via ``Path(__file__).resolve()`` with zero hardcoded user paths.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

SCRIPT_PATH = Path(__file__).resolve()
SCRIPTS_DIR = SCRIPT_PATH.parent
PLUGIN_ROOT = SCRIPTS_DIR.parent

CONTRACT_FILENAME = "02_boundary_contract.md"
LOCK_FILENAME = ".contract.sha256"
STATE_FILENAME = ".gate_state.json"
RISK_LEDGER_FILENAME = "01_risk_ledger.md"
BLUEPRINT_FILENAME = "03_protocol_blueprint.md"
CANDIDATE_FILENAME = "04_candidate_protocol.md"
MANIFEST_FILENAME = "04_evidence_manifest.md"
VERDICT_JSON_FILENAME = "05_judge_verdict.json"

REQUIRED_CONTRACT_SECTIONS: Tuple[Tuple[str, re.Pattern], ...] = (
    ("hard_constraints", re.compile(r"hard\s+constraints?", re.IGNORECASE)),
    (
        "controls_anti_artifact",
        re.compile(r"(?:controls?|anti-?artifact|redlines?)", re.IGNORECASE),
    ),
    (
        "quantitative_acceptance",
        re.compile(
            r"(?:quantitative\s+acceptance|acceptance\s+criteria|go\s*/\s*no-?go|go-?nogo)",
            re.IGNORECASE,
        ),
    ),
    (
        "do_not_do_blacklist",
        re.compile(r"(?:do-?not-?do|blacklist|negative\s+constraints?)", re.IGNORECASE),
    ),
)

VALID_VERDICTS = ("PASS", "CONDITIONAL_REVISE", "REJECT")
REQUIRED_DIMENSIONS = (
    "d1_hallucination",
    "d2_dual_artifacts",
    "d3_contract_compliance",
    "d4_bench_feasibility",
)
REQUIRED_VERDICT_KEYS = (
    "verdict",
    "round",
    "max_veto_cycles",
    "mechanical_audit_passed",
    "critical_count",
    "minor_count",
    "dimensions",
    "defects",
    "escalate_to_stage_2",
)
REQUIRED_DEFECT_KEYS = (
    "defect_id",
    "dimension",
    "severity",
    "location",
    "conflict",
    "minimal_fix",
)

PLACEHOLDER_LOCATORS = frozenset({"", "-", "--", "tbd", "todo", "n/a", "na", "none", "???", "..."})

RE_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
RE_FENCE = re.compile(r"^\s*(?:```|~~~)")
RE_DO_NOT_LINE = re.compile(r"\bDO-NOT-[A-Za-z0-9_-]+\b")
RE_BACKTICK_BLACKLIST = re.compile(r"`BLACKLIST:\s*([^`]+)`", re.IGNORECASE)
RE_PLAIN_BLACKLIST = re.compile(r"(?<!`)BLACKLIST:\s*([^\n|`]+)", re.IGNORECASE)
RE_QUOTED_TOKEN = re.compile(r"`([^`\n]+)`|\"([^\"\n]+)\"")
RE_TRIAGE_TRACK = re.compile(r"\bTrack\s+(?:A|B1|B2)\b", re.IGNORECASE)
RE_ANY_EVIDENCE_TAG = re.compile(
    r"\[(?:VERIFIED(?:\s*:[^\]]*)?|LITERATURE-NEEDED(?:\s*:[^\]]*)?|PILOT-NEEDED(?:\s*:[^\]]*)?)\]",
    re.IGNORECASE,
)
RE_LIT_NEEDED = re.compile(r"\[LITERATURE-NEEDED(?:\s*:[^\]]*)?\]", re.IGNORECASE)
RE_VERIFIED_TAG = re.compile(r"\[VERIFIED(?:\s*:\s*([^\]]*))?\]", re.IGNORECASE)
RE_PILOT_TAG = re.compile(r"\[PILOT-NEEDED(?:\s*:\s*([^\]]*))?\]", re.IGNORECASE)
RE_RECIPE_HEADING = re.compile(
    r"\b(?:step-by-step|experimental\s+protocol|procedure|recipe|step\s+1|materials\s+and\s+methods|sop)\b",
    re.IGNORECASE,
)
RE_REDTEAM_FRAMING = re.compile(
    r"\b(?:risk|failure|anti-?pattern|red-?team|avoid|warning|do\s+not|confounder|artifact|fmea|kill)\b",
    re.IGNORECASE,
)
RE_EV_BULLET = re.compile(r"^\s*[-*+]\s*(?:\*\*|`)?(EV-[A-Za-z0-9_-]+)(?:\*\*|`)?\s*[:|—-]\s*(.+)$")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_markdown_sections(text: str) -> List[Dict[str, Any]]:
    """Parse markdown headings and their body lines outside fenced code blocks."""
    lines = text.splitlines()
    headings: List[Tuple[int, int, str]] = []
    in_fence = False
    for idx, line in enumerate(lines):
        if RE_FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = RE_HEADING.match(line)
        if m:
            headings.append((idx, len(m.group(1)), m.group(2).strip()))

    sections: List[Dict[str, Any]] = []
    for pos, (start_line, level, title) in enumerate(headings):
        end_line = len(lines)
        for next_line, next_level, _ in headings[pos + 1 :]:
            if next_level <= level:
                end_line = next_line
                break
        body_lines = lines[start_line + 1 : end_line]
        sections.append(
            {
                "line": start_line + 1,
                "level": level,
                "title": title,
                "body": "\n".join(body_lines),
                "body_lines": body_lines,
            }
        )
    return sections


def _split_blacklist_payload(raw_payload: str) -> List[str]:
    """Split a BLACKLIST payload into normalized forbidden terms."""
    cleaned = raw_payload.strip()
    if cleaned.endswith(")") and "(" not in cleaned:
        cleaned = cleaned[:-1].strip()
    parts = re.split(r"[,;]", cleaned)
    terms: List[str] = []
    for part in parts:
        token = part.strip().strip("`\"'").strip()
        if token.endswith(")") and "(" not in token:
            token = token[:-1].strip().strip("`\"'").strip()
        if token:
            terms.append(token)
    return terms


def _dedupe_preserve(items: Sequence[str]) -> List[str]:
    seen: Set[str] = set()
    out: List[str] = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def validate_contract_text(text: str) -> Tuple[bool, List[str], Dict[str, Any]]:
    """Validate 4 mandatory contract sections and extract Do-Not-Do metadata."""
    sections = parse_markdown_sections(text)
    matched: Dict[str, Dict[str, Any]] = {}
    missing: List[str] = []

    for sec_key, pattern in REQUIRED_CONTRACT_SECTIONS:
        found = None
        for sec in sections:
            if pattern.search(sec["title"]):
                found = sec
                break
        if found is None or not found["body"].strip():
            missing.append(sec_key)
        else:
            matched[sec_key] = found

    do_not_items: List[str] = []
    blacklist_terms: List[str] = []
    quoted_terms: List[str] = []

    do_not_sec = matched.get("do_not_do_blacklist")
    if do_not_sec is not None:
        for raw_line in do_not_sec["body_lines"]:
            line = raw_line.strip()
            if not line or line.startswith(">") or set(line) <= set("-|: "):
                continue
            if RE_DO_NOT_LINE.search(line):
                do_not_items.append(line)
                for qm in RE_QUOTED_TOKEN.finditer(line):
                    tok = (qm.group(1) or qm.group(2) or "").strip()
                    if tok and not tok.upper().startswith("BLACKLIST:"):
                        quoted_terms.append(tok)
            for bm in RE_BACKTICK_BLACKLIST.finditer(line):
                blacklist_terms.extend(_split_blacklist_payload(bm.group(1)))
            stripped_bt = RE_BACKTICK_BLACKLIST.sub("", line)
            for pm in RE_PLAIN_BLACKLIST.finditer(stripped_bt):
                blacklist_terms.extend(_split_blacklist_payload(pm.group(1)))

    meta = {
        "matched_sections": {k: v["title"] for k, v in matched.items()},
        "do_not_items": do_not_items,
        "blacklist_terms": _dedupe_preserve(blacklist_terms),
        "quoted_terms": _dedupe_preserve(quoted_terms),
    }
    return (len(missing) == 0), missing, meta


def _update_gate_state(run_dir: Path, patch: Dict[str, Any]) -> Path:
    state_path = run_dir / STATE_FILENAME
    state: Dict[str, Any] = {}
    if state_path.is_file():
        try:
            loaded = json.loads(state_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                state = loaded
        except (OSError, json.JSONDecodeError):
            state = {}
    state.setdefault("run_dir", str(run_dir.resolve()))
    state.setdefault("stages", {})
    state.update(patch)
    state["updated_at"] = utc_now_iso()
    state_path.write_text(json.dumps(state, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    return state_path


def cmd_init(run_dir: Path) -> Tuple[int, Dict[str, Any]]:
    run_dir.mkdir(parents=True, exist_ok=True)
    state_path = run_dir / STATE_FILENAME
    initial_state = {
        "run_dir": str(run_dir.resolve()),
        "initialized_at": utc_now_iso(),
        "updated_at": utc_now_iso(),
        "contract_locked": False,
        "stages": {},
    }
    state_path.write_text(json.dumps(initial_state, indent=2) + "\n", encoding="utf-8")
    return 0, {
        "ok": True,
        "command": "init",
        "run_dir": str(run_dir.resolve()),
        "state_file": str(state_path.resolve()),
    }


def cmd_lock_contract(
    run_dir: Path,
    max_veto: int = 2,
    extra_blacklist_terms: Optional[Sequence[str]] = None,
) -> Tuple[int, Dict[str, Any]]:
    if max_veto < 1:
        return 2, {
            "ok": False,
            "code": "INVALID_MAX_VETO",
            "message": f"--max-veto must be >= 1 (got {max_veto})",
        }

    contract_path = run_dir / CONTRACT_FILENAME
    if not contract_path.is_file():
        return 2, {
            "ok": False,
            "code": "CONTRACT_MISSING",
            "message": f"Required contract file not found: {contract_path}",
        }

    text = contract_path.read_text(encoding="utf-8")
    valid, missing, meta = validate_contract_text(text)
    if not valid:
        return 2, {
            "ok": False,
            "code": "CONTRACT_SCHEMA_ERROR",
            "missing_sections": missing,
            "message": "02_boundary_contract.md is missing required non-empty sections: "
            + ", ".join(missing),
        }

    cleaned_extra = [t.strip() for t in (extra_blacklist_terms or []) if str(t).strip()]
    merged_blacklist = _dedupe_preserve(list(meta["blacklist_terms"]) + cleaned_extra)

    digest = sha256_file(contract_path)
    lock_payload = {
        "file": CONTRACT_FILENAME,
        "sha256": digest,
        "locked_at": utc_now_iso(),
        "veto_round": 0,
        "max_veto_cycles": int(max_veto),
        "do_not_items": meta["do_not_items"],
        "blacklist_terms": merged_blacklist,
        "quoted_terms": meta["quoted_terms"],
    }
    lock_path = run_dir / LOCK_FILENAME
    lock_path.write_text(json.dumps(lock_payload, indent=2) + "\n", encoding="utf-8")
    _update_gate_state(
        run_dir,
        {
            "contract_locked": True,
            "contract_sha256": digest,
            "max_veto_cycles": int(max_veto),
        },
    )
    return 0, {
        "ok": True,
        "command": "lock-contract",
        "lock_file": str(lock_path.resolve()),
        **lock_payload,
    }


def verify_lock_internal(run_dir: Path) -> Tuple[int, Dict[str, Any]]:
    lock_path = run_dir / LOCK_FILENAME
    contract_path = run_dir / CONTRACT_FILENAME

    if not lock_path.is_file():
        return 2, {
            "ok": False,
            "passed": False,
            "code": "CONTRACT_TAMPERED",
            "severity": "CRITICAL",
            "reason": f"Lockfile missing: {LOCK_FILENAME}",
            "expected_sha256": None,
            "actual_sha256": sha256_file(contract_path) if contract_path.is_file() else None,
        }

    try:
        lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
        if not isinstance(lock_data, dict) or not isinstance(lock_data.get("sha256"), str):
            raise ValueError("Missing sha256 string in lockfile")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        return 2, {
            "ok": False,
            "passed": False,
            "code": "CONTRACT_TAMPERED",
            "severity": "CRITICAL",
            "reason": f"Malformed lockfile {LOCK_FILENAME}: {exc}",
            "expected_sha256": None,
            "actual_sha256": sha256_file(contract_path) if contract_path.is_file() else None,
        }

    expected_sha = lock_data["sha256"]
    if not contract_path.is_file():
        return 2, {
            "ok": False,
            "passed": False,
            "code": "CONTRACT_TAMPERED",
            "severity": "CRITICAL",
            "reason": f"Locked contract file missing: {CONTRACT_FILENAME}",
            "expected_sha256": expected_sha,
            "actual_sha256": None,
        }

    actual_sha = sha256_file(contract_path)
    if actual_sha != expected_sha:
        return 2, {
            "ok": False,
            "passed": False,
            "code": "CONTRACT_TAMPERED",
            "severity": "CRITICAL",
            "reason": "SHA-256 mismatch: 02_boundary_contract.md was modified after Gate 2 lock.",
            "expected_sha256": expected_sha,
            "actual_sha256": actual_sha,
        }

    return 0, {
        "ok": True,
        "passed": True,
        "code": "LOCK_VERIFIED",
        "file": CONTRACT_FILENAME,
        "sha256": actual_sha,
        "locked_at": lock_data.get("locked_at"),
        "veto_round": int(lock_data.get("veto_round", 0)),
        "max_veto_cycles": int(lock_data.get("max_veto_cycles", 2)),
        "blacklist_terms": list(lock_data.get("blacklist_terms", [])),
    }


def _make_finding(
    findings: List[Dict[str, Any]],
    prefix: str,
    code: str,
    severity: str,
    location: str,
    message: str,
) -> None:
    findings.append(
        {
            "id": f"{prefix}-{len(findings) + 1:03d}",
            "code": code,
            "severity": severity,
            "location": location,
            "message": message,
        }
    )


def _summarize_findings(
    stage: int, run_dir: Path, findings: List[Dict[str, Any]], extra: Optional[Dict[str, Any]] = None
) -> Tuple[int, Dict[str, Any]]:
    critical_count = sum(1 for f in findings if f["severity"] == "CRITICAL")
    minor_count = sum(1 for f in findings if f["severity"] == "MINOR")
    passed = critical_count == 0
    payload: Dict[str, Any] = {
        "stage": stage,
        "run_dir": str(run_dir.resolve()),
        "passed": passed,
        "critical_count": critical_count,
        "minor_count": minor_count,
        "findings": findings,
    }
    if extra:
        payload.update(extra)
    return (0 if passed else 2), payload


def _split_markdown_table_row(line: str) -> List[str]:
    """Split a markdown table row on unescaped pipes and unescape ``\\|``."""
    inner = line
    if inner.startswith("|"):
        inner = inner[1:]
    if re.search(r"(?<!\\)\|$", inner):
        inner = inner[:-1]
    return [c.replace(r"\|", "|").strip() for c in re.split(r"(?<!\\)\|", inner)]


def _parse_evidence_manifest(text: str) -> Tuple[Dict[str, Dict[str, Any]], Set[str], List[Tuple[str, int]]]:
    """Parse 04_evidence_manifest.md evidence table and EV-* bullets.

    Table-header aware: ignores non-evidence tables such as the downgraded
    Pilot traceability ledger (header starting with ``Pilot ID``).
    Returns (entries_by_id, all_locators_lower, duplicate_ids_with_line).
    """
    entries: Dict[str, Dict[str, Any]] = {}
    locators: Set[str] = set()
    duplicates: List[Tuple[str, int]] = []
    in_fence = False
    in_table = False
    table_is_evidence = True

    ev_header_names = frozenset({"ev-id", "ev id", "id", "evidence id", "source id"})
    non_ev_header_names = frozenset(
        {"pilot id", "pilot-id", "gate id", "metric id", "check", "redline id", "constraint id"}
    )

    for idx, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if RE_FENCE.match(line):
            in_fence = not in_fence
            in_table = False
            table_is_evidence = True
            continue
        if in_fence:
            continue
        if not line:
            in_table = False
            table_is_evidence = True
            continue

        if re.search(r"(?<!\\)\|", line):
            cells = _split_markdown_table_row(line)
            if len(cells) >= 2:
                if all(re.fullmatch(r"[:\-\s]+", c or "-") for c in cells):
                    continue
                first_cell = cells[0].strip("*` ").strip()
                first_lower = first_cell.lower()
                if not in_table:
                    in_table = True
                    if first_lower in ev_header_names:
                        table_is_evidence = True
                        continue
                    if first_lower in non_ev_header_names:
                        table_is_evidence = False
                        continue
                    table_is_evidence = True
                elif first_lower in ev_header_names:
                    table_is_evidence = True
                    continue
                elif first_lower in non_ev_header_names:
                    table_is_evidence = False
                    continue

                if not table_is_evidence or not first_cell:
                    continue

                locator = cells[3].strip("` ").strip() if len(cells) >= 4 else ""
                if first_cell in entries:
                    duplicates.append((first_cell, idx))
                entries[first_cell] = {
                    "id": first_cell,
                    "line": idx,
                    "cells": cells,
                    "locator": locator,
                }
                if locator and locator.lower() not in PLACEHOLDER_LOCATORS:
                    locators.add(locator.lower())
            continue

        in_table = False
        table_is_evidence = True
        bm = RE_EV_BULLET.match(raw_line)
        if bm:
            ev_id = bm.group(1).strip()
            rest = bm.group(2).strip()
            if ev_id in entries:
                duplicates.append((ev_id, idx))
            entries[ev_id] = {
                "id": ev_id,
                "line": idx,
                "cells": [ev_id, rest],
                "locator": rest,
            }
            if rest.lower() not in PLACEHOLDER_LOCATORS:
                locators.add(rest.lower())

    return entries, locators, duplicates


def _compile_blacklist_pattern(term: str) -> re.Pattern:
    escaped = re.escape(term)
    if re.match(r"^[A-Za-z0-9]", term) and re.search(r"[A-Za-z0-9]$", term):
        return re.compile(r"(?<!\w)" + escaped + r"(?!\w)", re.IGNORECASE)
    return re.compile(escaped, re.IGNORECASE)


def audit_stage_1(run_dir: Path) -> Tuple[int, Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    ledger_path = run_dir / RISK_LEDGER_FILENAME
    if not ledger_path.is_file():
        _make_finding(
            findings,
            "G1",
            "MISSING_ARTIFACT",
            "CRITICAL",
            RISK_LEDGER_FILENAME,
            f"Required Stage 1 artifact missing: {RISK_LEDGER_FILENAME}",
        )
        return _summarize_findings(1, run_dir, findings)

    text = ledger_path.read_text(encoding="utf-8")
    if not text.strip():
        _make_finding(
            findings,
            "G1",
            "EMPTY_ARTIFACT",
            "CRITICAL",
            RISK_LEDGER_FILENAME,
            f"{RISK_LEDGER_FILENAME} is empty.",
        )
        return _summarize_findings(1, run_dir, findings)

    sections = parse_markdown_sections(text)
    h2_sections = [s for s in sections if s["level"] == 2]
    if len(h2_sections) < 5:
        _make_finding(
            findings,
            "G1",
            "INCOMPLETE_RISK_LEDGER",
            "CRITICAL",
            RISK_LEDGER_FILENAME,
            f"Expected at least 5 mandatory level-2 sections in {RISK_LEDGER_FILENAME}, found {len(h2_sections)}.",
        )

    for sec in sections:
        if RE_RECIPE_HEADING.search(sec["title"]) and not RE_REDTEAM_FRAMING.search(sec["title"]):
            _make_finding(
                findings,
                "G1",
                "PREMATURE_ANCHORING",
                "MINOR",
                f"{RISK_LEDGER_FILENAME}:{sec['line']}",
                f"Potential premature recipe/procedure heading without red-team framing: '{sec['title']}'",
            )

    return _summarize_findings(1, run_dir, findings, {"h2_section_count": len(h2_sections)})


def audit_stage_2(run_dir: Path) -> Tuple[int, Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    lock_rc, lock_res = verify_lock_internal(run_dir)
    if lock_rc != 0:
        _make_finding(
            findings,
            "G2",
            lock_res.get("code", "CONTRACT_TAMPERED"),
            "CRITICAL",
            CONTRACT_FILENAME,
            lock_res.get("reason", "Contract lock verification failed."),
        )
        return _summarize_findings(2, run_dir, findings, {"lock": lock_res})

    contract_text = (run_dir / CONTRACT_FILENAME).read_text(encoding="utf-8")
    valid, missing, _ = validate_contract_text(contract_text)
    if not valid:
        _make_finding(
            findings,
            "G2",
            "CONTRACT_SCHEMA_ERROR",
            "CRITICAL",
            CONTRACT_FILENAME,
            "Locked contract missing mandatory sections: " + ", ".join(missing),
        )
    return _summarize_findings(2, run_dir, findings, {"lock": lock_res})


def audit_stage_3(run_dir: Path) -> Tuple[int, Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    lock_rc, lock_res = verify_lock_internal(run_dir)
    if lock_rc != 0:
        _make_finding(
            findings,
            "G3",
            lock_res.get("code", "CONTRACT_TAMPERED"),
            "CRITICAL",
            CONTRACT_FILENAME,
            lock_res.get("reason", "Contract lock verification failed."),
        )

    bp_path = run_dir / BLUEPRINT_FILENAME
    if not bp_path.is_file():
        _make_finding(
            findings,
            "G3",
            "MISSING_ARTIFACT",
            "CRITICAL",
            BLUEPRINT_FILENAME,
            f"Required Stage 3 artifact missing: {BLUEPRINT_FILENAME}",
        )
        return _summarize_findings(3, run_dir, findings, {"lock": lock_res})

    text = bp_path.read_text(encoding="utf-8")
    if not RE_TRIAGE_TRACK.search(text):
        _make_finding(
            findings,
            "G3",
            "MISSING_TRIAGE_DECISION",
            "CRITICAL",
            BLUEPRINT_FILENAME,
            "03_protocol_blueprint.md must state a parallelism triage decision (Track A / Track B1 / Track B2).",
        )

    tags_found = RE_ANY_EVIDENCE_TAG.findall(text)
    if not tags_found:
        _make_finding(
            findings,
            "G3",
            "MISSING_EVIDENCE_TAGS",
            "CRITICAL",
            BLUEPRINT_FILENAME,
            "03_protocol_blueprint.md contains no standard evidence tags ([VERIFIED:...], [LITERATURE-NEEDED], or [PILOT-NEEDED:...]).",
        )

    return _summarize_findings(
        3,
        run_dir,
        findings,
        {"lock": lock_res, "evidence_tag_count": len(tags_found)},
    )


def audit_stage_4(
    run_dir: Path,
    extra_blacklist_terms: Optional[Sequence[str]] = None,
) -> Tuple[int, Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    lock_rc, lock_res = verify_lock_internal(run_dir)
    if lock_rc != 0:
        _make_finding(
            findings,
            "G4",
            lock_res.get("code", "CONTRACT_TAMPERED"),
            "CRITICAL",
            CONTRACT_FILENAME,
            lock_res.get("reason", "Contract lock verification failed."),
        )

    cand_path = run_dir / CANDIDATE_FILENAME
    man_path = run_dir / MANIFEST_FILENAME

    if not cand_path.is_file():
        _make_finding(
            findings,
            "G4",
            "MISSING_ARTIFACT",
            "CRITICAL",
            CANDIDATE_FILENAME,
            f"Required Stage 4 artifact missing: {CANDIDATE_FILENAME}",
        )
    if not man_path.is_file():
        _make_finding(
            findings,
            "G4",
            "MISSING_ARTIFACT",
            "CRITICAL",
            MANIFEST_FILENAME,
            f"Required Stage 4 artifact missing: {MANIFEST_FILENAME}",
        )

    if not cand_path.is_file() or not man_path.is_file():
        return _summarize_findings(4, run_dir, findings, {"lock": lock_res})

    cand_text = cand_path.read_text(encoding="utf-8")
    man_text = man_path.read_text(encoding="utf-8")

    if not cand_text.strip():
        _make_finding(
            findings,
            "G4",
            "EMPTY_ARTIFACT",
            "CRITICAL",
            CANDIDATE_FILENAME,
            f"{CANDIDATE_FILENAME} is empty.",
        )
    if not man_text.strip():
        _make_finding(
            findings,
            "G4",
            "EMPTY_ARTIFACT",
            "CRITICAL",
            MANIFEST_FILENAME,
            f"{MANIFEST_FILENAME} is empty.",
        )

    # Parse manifest entries
    manifest_entries, manifest_locators, duplicate_ids = _parse_evidence_manifest(man_text)
    manifest_ids_lower = {k.lower(): k for k in manifest_entries}

    for dup_id, dup_line in duplicate_ids:
        _make_finding(
            findings,
            "G4",
            "DUPLICATE_EVIDENCE_ID",
            "MINOR",
            f"{MANIFEST_FILENAME}:{dup_line}",
            f"Duplicate evidence ID '{dup_id}' in {MANIFEST_FILENAME}.",
        )

    for ev_id, entry in manifest_entries.items():
        if len(entry["cells"]) >= 4:
            if entry["locator"].lower() in PLACEHOLDER_LOCATORS:
                _make_finding(
                    findings,
                    "G4",
                    "EMPTY_EVIDENCE_LOCATOR",
                    "CRITICAL",
                    f"{MANIFEST_FILENAME}:{entry['line']}",
                    f"Evidence entry '{ev_id}' has an empty or placeholder Verifiable Locator.",
                )

    # Collect explicit BLACKLIST terms from lockfile, contract, and repeatable CLI --blacklist-term flags
    blacklist_terms: List[str] = list(lock_res.get("blacklist_terms", []))
    do_not_items: List[str] = []
    contract_path = run_dir / CONTRACT_FILENAME
    if contract_path.is_file():
        _, _, contract_meta = validate_contract_text(contract_path.read_text(encoding="utf-8"))
        do_not_items = list(contract_meta["do_not_items"])
        blacklist_terms = _dedupe_preserve(blacklist_terms + contract_meta["blacklist_terms"])
    if extra_blacklist_terms:
        cleaned_extra = [t.strip() for t in extra_blacklist_terms if str(t).strip()]
        blacklist_terms = _dedupe_preserve(blacklist_terms + cleaned_extra)
    if do_not_items and not blacklist_terms:
        _make_finding(
            findings,
            "G4",
            "BLACKLIST_NO_MACHINE_TERMS",
            "MINOR",
            CONTRACT_FILENAME,
            f"Contract Do-Not-Do section declares {len(do_not_items)} prose DO-NOT rule(s) "
            "but 0 machine-readable BLACKLIST terms were loaded. Add explicit `BLACKLIST: <term>` "
            "markers at Gate 2 or pass repeatable --blacklist-term <TERM> flags to prevent fail-open scanning.",
        )
    blacklist_patterns = [(term, _compile_blacklist_pattern(term)) for term in blacklist_terms]

    verified_count = 0
    pilot_count = 0

    for line_no, line in enumerate(cand_text.splitlines(), start=1):
        # 1. Check unresolved [LITERATURE-NEEDED]
        for lm in RE_LIT_NEEDED.finditer(line):
            _make_finding(
                findings,
                "G4",
                "UNRESOLVED_LITERATURE_NEEDED",
                "CRITICAL",
                f"{CANDIDATE_FILENAME}:{line_no}",
                f"Unresolved {lm.group(0)} tag remaining in {CANDIDATE_FILENAME}. Promote to [VERIFIED: EV-xxx] or downgrade to [PILOT-NEEDED: <range>].",
            )

        # 2. Check [VERIFIED: ...] cross-references against 04_evidence_manifest.md
        for vm in RE_VERIFIED_TAG.finditer(line):
            verified_count += 1
            raw_refs = (vm.group(1) or "").strip()
            if not raw_refs:
                _make_finding(
                    findings,
                    "G4",
                    "EMPTY_VERIFIED_TAG",
                    "CRITICAL",
                    f"{CANDIDATE_FILENAME}:{line_no}",
                    "Empty [VERIFIED] tag without an EV-ID or verifiable reference.",
                )
                continue
            for ref in [r.strip() for r in re.split(r"[,;]", raw_refs) if r.strip()]:
                ref_low = ref.lower()
                if ref_low not in manifest_ids_lower and ref_low not in manifest_locators:
                    _make_finding(
                        findings,
                        "G4",
                        "UNVERIFIED_EVIDENCE_ID",
                        "CRITICAL",
                        f"{CANDIDATE_FILENAME}:{line_no}",
                        f"Reference '{ref}' in [VERIFIED: {raw_refs}] is missing from {MANIFEST_FILENAME}.",
                    )

        # 3. Check [PILOT-NEEDED: <range>] completeness
        for pm in RE_PILOT_TAG.finditer(line):
            pilot_count += 1
            spec = (pm.group(1) or "").strip()
            if not spec:
                _make_finding(
                    findings,
                    "G4",
                    "PILOT_TAG_MISSING_RANGE",
                    "MINOR",
                    f"{CANDIDATE_FILENAME}:{line_no}",
                    "Bare [PILOT-NEEDED] tag without an explicit range or acceptance criterion.",
                )

        # 4. Scan against explicit Do-Not-Do BLACKLIST terms
        for term, pat in blacklist_patterns:
            if pat.search(line):
                snippet = line.strip()
                if len(snippet) > 120:
                    snippet = snippet[:117] + "..."
                _make_finding(
                    findings,
                    "G4",
                    "BLACKLIST_LEAK",
                    "CRITICAL",
                    f"{CANDIDATE_FILENAME}:{line_no}",
                    f"Forbidden BLACKLIST term '{term}' detected in candidate protocol: {snippet}",
                )

    if verified_count == 0 and pilot_count == 0 and cand_text.strip():
        _make_finding(
            findings,
            "G4",
            "NO_EVIDENCE_TAGS",
            "CRITICAL",
            CANDIDATE_FILENAME,
            f"{CANDIDATE_FILENAME} contains zero [VERIFIED: ...] or [PILOT-NEEDED: ...] tags.",
        )

    return _summarize_findings(
        4,
        run_dir,
        findings,
        {
            "lock": lock_res,
            "manifest_entry_count": len(manifest_entries),
            "verified_tag_count": verified_count,
            "pilot_tag_count": pilot_count,
            "blacklist_terms_checked": blacklist_terms,
        },
    )


def _validate_verdict_schema(data: Any) -> List[str]:
    errors: List[str] = []
    if not isinstance(data, dict):
        return ["Verdict JSON root must be an object."]

    for key in REQUIRED_VERDICT_KEYS:
        if key not in data:
            errors.append(f"Missing required top-level key: '{key}'")

    if errors:
        return errors

    if data["verdict"] not in VALID_VERDICTS:
        errors.append(f"Invalid verdict '{data['verdict']}'; expected one of {VALID_VERDICTS}.")

    if isinstance(data["round"], bool) or not isinstance(data["round"], int) or data["round"] < 1:
        errors.append("'round' must be an integer >= 1.")

    if (
        isinstance(data["max_veto_cycles"], bool)
        or not isinstance(data["max_veto_cycles"], int)
        or data["max_veto_cycles"] < 1
    ):
        errors.append("'max_veto_cycles' must be an integer >= 1.")

    if not isinstance(data["mechanical_audit_passed"], bool):
        errors.append("'mechanical_audit_passed' must be a boolean.")

    if (
        isinstance(data["critical_count"], bool)
        or not isinstance(data["critical_count"], int)
        or data["critical_count"] < 0
    ):
        errors.append("'critical_count' must be an integer >= 0.")

    if (
        isinstance(data["minor_count"], bool)
        or not isinstance(data["minor_count"], int)
        or data["minor_count"] < 0
    ):
        errors.append("'minor_count' must be an integer >= 0.")

    if not isinstance(data["escalate_to_stage_2"], bool):
        errors.append("'escalate_to_stage_2' must be a boolean.")

    dims = data["dimensions"]
    if not isinstance(dims, dict):
        errors.append("'dimensions' must be an object.")
    else:
        for dim_key in REQUIRED_DIMENSIONS:
            if dim_key not in dims:
                errors.append(f"Missing required dimension: 'dimensions.{dim_key}'")
            elif not isinstance(dims[dim_key], dict):
                errors.append(f"'dimensions.{dim_key}' must be an object.")
            else:
                d_obj = dims[dim_key]
                if d_obj.get("status") not in ("PASS", "FAIL"):
                    errors.append(f"'dimensions.{dim_key}.status' must be 'PASS' or 'FAIL'.")
                if not isinstance(d_obj.get("summary"), str) or not d_obj["summary"].strip():
                    errors.append(f"'dimensions.{dim_key}.summary' must be a non-empty string.")

    defects = data["defects"]
    if not isinstance(defects, list):
        errors.append("'defects' must be an array.")
    else:
        for idx, defect in enumerate(defects):
            if not isinstance(defect, dict):
                errors.append(f"'defects[{idx}]' must be an object.")
                continue
            for d_key in REQUIRED_DEFECT_KEYS:
                if d_key not in defect:
                    errors.append(f"Missing required key 'defects[{idx}].{d_key}'.")
            if "severity" in defect and defect["severity"] not in ("CRITICAL", "MINOR"):
                errors.append(f"'defects[{idx}].severity' must be 'CRITICAL' or 'MINOR'.")

    return errors


def cmd_check_verdict(
    run_dir: Path,
    verdict_path: Path,
    bump_round: bool = False,
    in_place: bool = False,
    extra_blacklist_terms: Optional[Sequence[str]] = None,
) -> Tuple[int, Dict[str, Any]]:
    if not verdict_path.is_file():
        return 2, {
            "ok": False,
            "code": "VERDICT_MISSING",
            "message": f"Verdict JSON file not found: {verdict_path}",
        }

    try:
        raw_data = json.loads(verdict_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return 2, {
            "ok": False,
            "code": "VERDICT_PARSE_ERROR",
            "message": f"Failed to parse verdict JSON: {exc}",
        }

    schema_errors = _validate_verdict_schema(raw_data)
    if schema_errors:
        return 2, {
            "ok": False,
            "code": "VERDICT_SCHEMA_ERROR",
            "errors": schema_errors,
            "message": "Verdict JSON failed schema validation.",
        }

    lock_rc, lock_res = verify_lock_internal(run_dir)
    stage4_rc, stage4_res = audit_stage_4(
        run_dir, extra_blacklist_terms=extra_blacklist_terms
    )

    lock_path = run_dir / LOCK_FILENAME
    lock_json: Optional[Dict[str, Any]] = None
    if lock_path.is_file():
        try:
            loaded_lock = json.loads(lock_path.read_text(encoding="utf-8"))
            if isinstance(loaded_lock, dict):
                lock_json = loaded_lock
        except (OSError, json.JSONDecodeError):
            lock_json = None

    prior_veto_round = int(lock_json.get("veto_round", 0)) if lock_json else 0
    contract_max_veto = int(lock_json.get("max_veto_cycles", 2)) if lock_json else raw_data["max_veto_cycles"]
    effective_max_veto = min(contract_max_veto, int(raw_data["max_veto_cycles"]))

    if bump_round:
        effective_round = max(prior_veto_round + 1, int(raw_data["round"]))
        if lock_json is not None:
            lock_json["veto_round"] = effective_round
            lock_path.write_text(json.dumps(lock_json, indent=2) + "\n", encoding="utf-8")
    else:
        effective_round = max(prior_veto_round, int(raw_data["round"]))

    defect_criticals = sum(1 for d in raw_data["defects"] if d["severity"] == "CRITICAL")
    defect_minors = sum(1 for d in raw_data["defects"] if d["severity"] == "MINOR")
    effective_judge_criticals = max(int(raw_data["critical_count"]), defect_criticals)
    effective_judge_minors = max(int(raw_data["minor_count"]), defect_minors)

    mechanical_passed = (lock_rc == 0) and (stage4_res["critical_count"] == 0) and bool(
        raw_data["mechanical_audit_passed"]
    )

    override_reasons: List[str] = []
    if lock_rc != 0:
        override_reasons.append(f"CONTRACT_TAMPERED: {lock_res.get('reason', 'verify-lock failed')}")
    if stage4_res["critical_count"] > 0:
        override_reasons.append(
            f"STAGE4_MECHANICAL_CRITICAL: stage 4 audit reported {stage4_res['critical_count']} critical finding(s)"
        )
    if not raw_data["mechanical_audit_passed"]:
        override_reasons.append("MECHANICAL_AUDIT_FAILED: verdict.mechanical_audit_passed is false")
    if effective_judge_criticals > 0:
        override_reasons.append(f"JUDGE_CRITICAL: critical_count={effective_judge_criticals}")
    if effective_judge_minors > 2:
        override_reasons.append(f"MINOR_THRESHOLD_EXCEEDED: minor_count={effective_judge_minors} > 2")

    failed_dims = [
        k for k in REQUIRED_DIMENSIONS if raw_data["dimensions"][k]["status"] != "PASS"
    ]
    if failed_dims:
        override_reasons.append("DIMENSION_FAIL: " + ", ".join(failed_dims))

    raw_verdict = raw_data["verdict"]
    final_verdict = raw_verdict
    overridden = False

    if raw_verdict == "PASS" and override_reasons:
        overridden = True
        if effective_round < effective_max_veto:
            final_verdict = "CONDITIONAL_REVISE"
        else:
            final_verdict = "REJECT"

    if final_verdict != "PASS" and effective_round >= effective_max_veto:
        if final_verdict != "REJECT":
            overridden = True
            override_reasons.append(
                f"CONVERGENCE_CAP_REACHED: round {effective_round} >= max_veto_cycles {effective_max_veto}"
            )
        final_verdict = "REJECT"

    escalate_to_stage_2 = final_verdict == "REJECT"

    enforced_verdict = dict(raw_data)
    enforced_verdict["verdict"] = final_verdict
    enforced_verdict["round"] = effective_round
    enforced_verdict["max_veto_cycles"] = effective_max_veto
    enforced_verdict["mechanical_audit_passed"] = mechanical_passed
    enforced_verdict["critical_count"] = max(effective_judge_criticals, stage4_res["critical_count"])
    enforced_verdict["minor_count"] = effective_judge_minors
    enforced_verdict["escalate_to_stage_2"] = escalate_to_stage_2

    if in_place:
        verdict_path.write_text(json.dumps(enforced_verdict, indent=2) + "\n", encoding="utf-8")

    exit_code = 0 if final_verdict == "PASS" else (1 if final_verdict == "CONDITIONAL_REVISE" else 2)
    return exit_code, {
        "ok": exit_code == 0,
        "command": "check-verdict",
        "raw_verdict": raw_verdict,
        "final_verdict": final_verdict,
        "overridden": overridden,
        "override_reasons": override_reasons,
        "round": effective_round,
        "max_veto_cycles": effective_max_veto,
        "escalate_to_stage_2": escalate_to_stage_2,
        "mechanical_audit_passed": mechanical_passed,
        "stage4_critical_count": stage4_res["critical_count"],
        "stage4_minor_count": stage4_res["minor_count"],
        "enforced_verdict": enforced_verdict,
    }


def audit_stage_5(
    run_dir: Path,
    verdict_path: Optional[Path] = None,
    extra_blacklist_terms: Optional[Sequence[str]] = None,
) -> Tuple[int, Dict[str, Any]]:
    s4_rc, s4_res = audit_stage_4(run_dir, extra_blacklist_terms=extra_blacklist_terms)
    v_path = verdict_path if verdict_path is not None else (run_dir / VERDICT_JSON_FILENAME)
    v_rc, v_res = cmd_check_verdict(
        run_dir,
        v_path,
        bump_round=False,
        in_place=False,
        extra_blacklist_terms=extra_blacklist_terms,
    )

    findings = list(s4_res["findings"])
    if v_rc != 0:
        sev = "CRITICAL" if v_rc == 2 else "MINOR"
        code = v_res.get("code", f"VERDICT_{v_res.get('final_verdict', 'ERROR')}")
        msg = v_res.get("message") or (
            f"Final verdict is {v_res.get('final_verdict')} (overrides: {v_res.get('override_reasons', [])})"
        )
        _make_finding(findings, "G5", code, sev, v_path.name, msg)

    critical_count = sum(1 for f in findings if f["severity"] == "CRITICAL")
    minor_count = sum(1 for f in findings if f["severity"] == "MINOR")
    passed = (s4_rc == 0) and (v_rc == 0)
    exit_code = 0 if passed else (1 if (s4_rc == 0 and v_rc == 1) else 2)

    return exit_code, {
        "stage": 5,
        "run_dir": str(run_dir.resolve()),
        "passed": passed,
        "critical_count": critical_count,
        "minor_count": minor_count,
        "findings": findings,
        "stage4_audit": s4_res,
        "verdict_check": v_res,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gate_guard.py",
        description="Deterministic gate, contract SHA-256 lock, evidence tag, and verdict validator.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize protocol run directory and .gate_state.json.")
    p_init.add_argument("--run-dir", required=True, help="Protocol run directory.")
    p_init.add_argument("--json", action="store_true", help="Emit JSON output (default).")

    p_lock = sub.add_parser(
        "lock-contract",
        help="Validate 02_boundary_contract.md 4 sections, extract DO-NOT/BLACKLIST terms, write .contract.sha256.",
    )
    p_lock.add_argument("--run-dir", required=True, help="Protocol run directory.")
    p_lock.add_argument(
        "--max-veto",
        type=int,
        default=2,
        help="Maximum allowed Stage 5 VETO revision cycles (default: 2).",
    )
    p_lock.add_argument(
        "--blacklist-term",
        action="append",
        default=[],
        help="Repeatable explicit forbidden term to store alongside extracted BLACKLIST terms.",
    )
    p_lock.add_argument("--json", action="store_true", help="Emit JSON output (default).")

    p_verify = sub.add_parser(
        "verify-lock",
        help="Verify SHA-256 integrity of 02_boundary_contract.md against .contract.sha256.",
    )
    p_verify.add_argument("--run-dir", required=True, help="Protocol run directory.")
    p_verify.add_argument("--json", action="store_true", help="Emit JSON output (default).")

    p_audit = sub.add_parser(
        "audit-stage",
        help="Run deterministic mechanical audit for stage 1, 2, 3, 4, or 5.",
    )
    p_audit.add_argument("--run-dir", required=True, help="Protocol run directory.")
    p_audit.add_argument(
        "--stage",
        required=True,
        type=int,
        choices=(1, 2, 3, 4, 5),
        help="Protocol stage number (1-5).",
    )
    p_audit.add_argument(
        "--verdict-json",
        default=None,
        help="Optional verdict JSON path for --stage 5 (defaults to <run_dir>/05_judge_verdict.json).",
    )
    p_audit.add_argument(
        "--blacklist-term",
        action="append",
        default=[],
        help="Repeatable explicit forbidden term enforced during stage 4/5 blacklist leak scanning.",
    )
    p_audit.add_argument("--json", action="store_true", help="Emit structured JSON output.")

    p_verdict = sub.add_parser(
        "check-verdict",
        help="Validate 05_judge_verdict.json schema and enforce mechanical override & convergence cap.",
    )
    p_verdict.add_argument("--run-dir", required=True, help="Protocol run directory.")
    p_verdict.add_argument("--verdict-json", required=True, help="Path to 05_judge_verdict.json.")
    p_verdict.add_argument(
        "--bump-round",
        action="store_true",
        help="Increment veto_round in .contract.sha256.",
    )
    p_verdict.add_argument(
        "--in-place",
        action="store_true",
        help="Overwrite --verdict-json with the mechanically enforced verdict.",
    )
    p_verdict.add_argument(
        "--blacklist-term",
        action="append",
        default=[],
        help="Repeatable explicit forbidden term forwarded to Stage 4 mechanical re-check.",
    )
    p_verdict.add_argument("--json", action="store_true", help="Emit JSON output (default).")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    ns = parser.parse_args(argv)
    run_dir = Path(ns.run_dir).expanduser()

    if ns.command == "init":
        rc, payload = cmd_init(run_dir)
    elif ns.command == "lock-contract":
        rc, payload = cmd_lock_contract(
            run_dir,
            max_veto=ns.max_veto,
            extra_blacklist_terms=ns.blacklist_term,
        )
    elif ns.command == "verify-lock":
        rc, payload = verify_lock_internal(run_dir)
    elif ns.command == "audit-stage":
        if ns.stage == 1:
            rc, payload = audit_stage_1(run_dir)
        elif ns.stage == 2:
            rc, payload = audit_stage_2(run_dir)
        elif ns.stage == 3:
            rc, payload = audit_stage_3(run_dir)
        elif ns.stage == 4:
            rc, payload = audit_stage_4(run_dir, extra_blacklist_terms=ns.blacklist_term)
        else:
            v_path = Path(ns.verdict_json).expanduser() if ns.verdict_json else None
            rc, payload = audit_stage_5(
                run_dir,
                verdict_path=v_path,
                extra_blacklist_terms=ns.blacklist_term,
            )
    elif ns.command == "check-verdict":
        rc, payload = cmd_check_verdict(
            run_dir=run_dir,
            verdict_path=Path(ns.verdict_json).expanduser(),
            bump_round=bool(ns.bump_round),
            in_place=bool(ns.in_place),
            extra_blacklist_terms=ns.blacklist_term,
        )
    else:
        rc, payload = 2, {"ok": False, "code": "UNKNOWN_COMMAND", "command": ns.command}

    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return rc


if __name__ == "__main__":
    sys.exit(main())
