#!/usr/bin/env python3
"""Comprehensive stdlib-only unittest suite for protocol-orchestrator scripts."""

from __future__ import annotations

import ast
import json
import py_compile
import re
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TESTS_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = TESTS_DIR.parent
SCRIPTS_DIR = PLUGIN_ROOT / "scripts"
GATE_GUARD = SCRIPTS_DIR / "gate_guard.py"
SCI_AUDIT = SCRIPTS_DIR / "sci_audit.py"
WF_FILES = (
    SCRIPTS_DIR / "wf_stage1_stress.py",
    SCRIPTS_DIR / "wf_stage4_fanout.py",
    SCRIPTS_DIR / "wf_stage5_judge.py",
)


def _run_cli(script: Path, cli_args: List[str]) -> Tuple[int, Dict[str, Any], str]:
    proc = subprocess.run(
        [sys.executable, str(script), *cli_args],
        capture_output=True,
        text=True,
        check=False,
    )
    payload: Dict[str, Any] = {}
    if proc.stdout.strip():
        payload = json.loads(proc.stdout)
    return proc.returncode, payload, proc.stderr


def _valid_contract_text(extra_blacklist: str = "`BLACKLIST: chloroform, DMSO`") -> str:
    return (
        "# 02_boundary_contract.md — Frozen Boundary Contract\n\n"
        "## Table 1: Hard Constraints (Non-Negotiable)\n"
        "| Constraint ID | Dimension | Locked Requirement |\n"
        "| :--- | :--- | :--- |\n"
        "| HC-1 | Scope | OECT stability benchmark at 25 C |\n\n"
        "## Table 2: Controls & Anti-Artifact Redlines\n"
        "| Redline ID | Target | Mandatory Control |\n"
        "| :--- | :--- | :--- |\n"
        "| AR-1 | Drift | Matched PBS blank control every 5 runs |\n\n"
        "## Table 3: Quantitative Acceptance Criteria (Go/No-Go)\n"
        "| Metric ID | Check | Pass Threshold |\n"
        "| :--- | :--- | :--- |\n"
        "| AC-1 | SNR | SNR >= 10 |\n\n"
        "## Table 4: Do-Not-Do Blacklist (Negative Constraints)\n"
        "> **PARSER SYNTAX:** Put forbidden tokens inside `BLACKLIST: <term>` below.\n"
        f"- **DO-NOT-1**: Never use toxic organic solvents — {extra_blacklist}\n"
        "- **DO-NOT-2**: Never drop blank vehicle control.\n"
    )


def _valid_manifest_text(include_pilot_table: bool = True) -> str:
    base = (
        "# 04_evidence_manifest.md\n\n"
        "## 2. Verifiable Evidence Table\n"
        "| EV-ID | Claim/Parameter | Source Type | Verifiable Locator (DOI / File:Line / LabNote ID) | Scope & Caveats |\n"
        "| :--- | :--- | :--- | :--- | :--- |\n"
        "| EV-001 | Annealing 120 C for 20 min | Paper | DOI:10.1038/s41563-020-0001 | PEDOT:PSS thin film |\n"
        "| EV-002 | Gate sweep -0.6 to 0.6 V | Lab Note | LN-20261101-01 | Ag/AgCl in 100 mM NaCl |\n"
    )
    if include_pilot_table:
        base += (
            "\n## 3. Downgraded Traceability Ledger\n"
            "| Pilot ID | Original Stage 3 Parameter | Assigned Tag | Bound Pilot Gate ID | Reason |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "| PILOT-001 | Crosslinker ratio | `[PILOT-NEEDED: 0.5-2.0% v/v]` | N/A | Substrate specific |\n"
        )
    return base


def _valid_candidate_text() -> str:
    return (
        "# 04_candidate_protocol.md\n\n"
        "## Materials & Parameters\n"
        "- Anneal PEDOT:PSS films at 120 C for 20 min [VERIFIED: EV-001].\n"
        "- Sweep gate bias from -0.6 to +0.6 V [VERIFIED: EV-002].\n"
        "- Crosslinker loading: [PILOT-NEEDED: 0.5-2.0% v/v GOPS].\n"
    )


def _valid_verdict_dict(
    verdict: str = "PASS",
    round_num: int = 1,
    max_veto: int = 2,
    mech_passed: bool = True,
    critical_count: int = 0,
    minor_count: int = 0,
    defects: Optional[List[Dict[str, Any]]] = None,
    escalate: bool = False,
    dim_fail: Optional[str] = None,
) -> Dict[str, Any]:
    dims = {
        "d1_hallucination": {"status": "PASS", "summary": "All EV-IDs verified."},
        "d2_dual_artifacts": {"status": "PASS", "summary": "Controls present; zero blacklist leaks."},
        "d3_contract_compliance": {"status": "PASS", "summary": "Matches locked contract."},
        "d4_bench_feasibility": {"status": "PASS", "summary": "Executable at bench."},
    }
    if dim_fail:
        dims[dim_fail] = {"status": "FAIL", "summary": "Failed check."}
    return {
        "verdict": verdict,
        "round": round_num,
        "max_veto_cycles": max_veto,
        "mechanical_audit_passed": mech_passed,
        "critical_count": critical_count,
        "minor_count": minor_count,
        "dimensions": dims,
        "defects": defects if defects is not None else [],
        "escalate_to_stage_2": escalate,
    }


class TestGateGuard(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.run_dir = Path(self._tmp.name) / "proto_run"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _setup_locked_stage4(self, contract_text: Optional[str] = None) -> None:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        (self.run_dir / "02_boundary_contract.md").write_text(
            contract_text if contract_text is not None else _valid_contract_text(),
            encoding="utf-8",
        )
        rc, _, _ = _run_cli(GATE_GUARD, ["lock-contract", "--run-dir", str(self.run_dir)])
        self.assertEqual(rc, 0)
        (self.run_dir / "04_evidence_manifest.md").write_text(_valid_manifest_text(), encoding="utf-8")
        (self.run_dir / "04_candidate_protocol.md").write_text(_valid_candidate_text(), encoding="utf-8")

    def test_init_creates_dir_and_state(self) -> None:
        rc, data, _ = _run_cli(GATE_GUARD, ["init", "--run-dir", str(self.run_dir)])
        self.assertEqual(rc, 0)
        self.assertTrue(data["ok"])
        self.assertTrue((self.run_dir / ".gate_state.json").is_file())

    def test_lock_contract_and_verify_lock_happy_path(self) -> None:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        (self.run_dir / "02_boundary_contract.md").write_text(_valid_contract_text(), encoding="utf-8")

        rc, lock_out, _ = _run_cli(
            GATE_GUARD, ["lock-contract", "--run-dir", str(self.run_dir), "--max-veto", "2"]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(lock_out["ok"])
        self.assertEqual(lock_out["veto_round"], 0)
        self.assertEqual(lock_out["max_veto_cycles"], 2)
        # Ignores blockquote `> PARSER SYNTAX ... BLACKLIST: <term>` and extracts real terms only
        self.assertEqual(lock_out["blacklist_terms"], ["chloroform", "DMSO"])
        self.assertEqual(len(lock_out["do_not_items"]), 2)

        rc_v, verify_out, _ = _run_cli(GATE_GUARD, ["verify-lock", "--run-dir", str(self.run_dir)])
        self.assertEqual(rc_v, 0)
        self.assertTrue(verify_out["passed"])
        self.assertEqual(verify_out["code"], "LOCK_VERIFIED")

    def test_lock_contract_rejects_missing_section(self) -> None:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        (self.run_dir / "02_boundary_contract.md").write_text(
            "## Table 1: Hard Constraints\n- HC-1\n\n## Table 2: Controls\n- AR-1\n",
            encoding="utf-8",
        )
        rc, out, _ = _run_cli(GATE_GUARD, ["lock-contract", "--run-dir", str(self.run_dir)])
        self.assertEqual(rc, 2)
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "CONTRACT_SCHEMA_ERROR")
        self.assertIn("quantitative_acceptance", out["missing_sections"])
        self.assertIn("do_not_do_blacklist", out["missing_sections"])

    def test_verify_lock_detects_tampering_and_missing_lock(self) -> None:
        self._setup_locked_stage4()
        # Tamper 1 character in contract
        contract_path = self.run_dir / "02_boundary_contract.md"
        contract_path.write_text(contract_path.read_text(encoding="utf-8") + "\nSneaky edit\n", encoding="utf-8")

        rc, out, _ = _run_cli(GATE_GUARD, ["verify-lock", "--run-dir", str(self.run_dir)])
        self.assertEqual(rc, 2)
        self.assertEqual(out["code"], "CONTRACT_TAMPERED")
        self.assertNotEqual(out["expected_sha256"], out["actual_sha256"])

        # Missing lockfile
        (self.run_dir / ".contract.sha256").unlink()
        rc2, out2, _ = _run_cli(GATE_GUARD, ["verify-lock", "--run-dir", str(self.run_dir)])
        self.assertEqual(rc2, 2)
        self.assertEqual(out2["code"], "CONTRACT_TAMPERED")

    def test_audit_stage1_valid_and_premature_anchoring(self) -> None:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        ledger = (
            "# 01_risk_ledger.md\n"
            "## 1. Premise Risks\n- RM-1\n"
            "## 2. Artifacts\n- RA-1\n"
            "## 3. FMEA\n- RF-1\n"
            "## 4. Critical Unknowns\n- UK-1\n"
            "## 5. Open Boundary Questions\n- BQ-1\n"
        )
        (self.run_dir / "01_risk_ledger.md").write_text(ledger, encoding="utf-8")
        rc, out, _ = _run_cli(GATE_GUARD, ["audit-stage", "--run-dir", str(self.run_dir), "--stage", "1", "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(out["critical_count"], 0)
        self.assertEqual(out["minor_count"], 0)

        # Add premature recipe heading
        (self.run_dir / "01_risk_ledger.md").write_text(
            ledger + "\n## Step-by-Step Experimental Protocol\n1. Mix 5 mM.\n",
            encoding="utf-8",
        )
        rc2, out2, _ = _run_cli(GATE_GUARD, ["audit-stage", "--run-dir", str(self.run_dir), "--stage", "1", "--json"])
        self.assertEqual(rc2, 0)
        self.assertEqual(out2["minor_count"], 1)
        self.assertEqual(out2["findings"][0]["code"], "PREMATURE_ANCHORING")

    def test_audit_stage3_blueprint_checks(self) -> None:
        self._setup_locked_stage4()
        bp = (
            "# 03_protocol_blueprint.md\n"
            "Triage Decision: **Track B1** (`run_workflow`).\n"
            "- Temp: 120 C [VERIFIED: EV-001]\n"
            "- Solvent: [LITERATURE-NEEDED]\n"
        )
        (self.run_dir / "03_protocol_blueprint.md").write_text(bp, encoding="utf-8")
        rc, out, _ = _run_cli(GATE_GUARD, ["audit-stage", "--run-dir", str(self.run_dir), "--stage", "3", "--json"])
        self.assertEqual(rc, 0)
        self.assertTrue(out["passed"])

        # Missing track and evidence tags -> CRITICAL
        (self.run_dir / "03_protocol_blueprint.md").write_text("# 03_protocol_blueprint.md\nJust prose.\n", encoding="utf-8")
        rc2, out2, _ = _run_cli(GATE_GUARD, ["audit-stage", "--run-dir", str(self.run_dir), "--stage", "3", "--json"])
        self.assertEqual(rc2, 2)
        codes = {f["code"] for f in out2["findings"]}
        self.assertIn("MISSING_TRIAGE_DECISION", codes)
        self.assertIn("MISSING_EVIDENCE_TAGS", codes)

    def test_audit_stage4_happy_and_failure_modes(self) -> None:
        self._setup_locked_stage4()
        rc, out, _ = _run_cli(GATE_GUARD, ["audit-stage", "--run-dir", str(self.run_dir), "--stage", "4", "--json"])
        self.assertEqual(rc, 0)
        self.assertTrue(out["passed"])
        self.assertEqual(out["critical_count"], 0)
        self.assertEqual(out["minor_count"], 0)

        # Unresolved [LITERATURE-NEEDED] + missing EV-999 + BLACKLIST leak (DMSO) + bare [PILOT-NEEDED]
        bad_candidate = (
            "# 04_candidate_protocol.md\n"
            "- Wash with 5% DMSO [VERIFIED: EV-001].\n"
            "- Unchecked param [VERIFIED: EV-999].\n"
            "- Pending lookup [LITERATURE-NEEDED].\n"
            "- Bare pilot tag [PILOT-NEEDED].\n"
        )
        (self.run_dir / "04_candidate_protocol.md").write_text(bad_candidate, encoding="utf-8")
        rc2, out2, _ = _run_cli(GATE_GUARD, ["audit-stage", "--run-dir", str(self.run_dir), "--stage", "4", "--json"])
        self.assertEqual(rc2, 2)
        self.assertFalse(out2["passed"])
        codes = {f["code"] for f in out2["findings"]}
        self.assertIn("BLACKLIST_LEAK", codes)
        self.assertIn("UNVERIFIED_EVIDENCE_ID", codes)
        self.assertIn("UNRESOLVED_LITERATURE_NEEDED", codes)
        self.assertIn("PILOT_TAG_MISSING_RANGE", codes)

    def test_audit_stage4_rejects_placeholder_manifest_locator(self) -> None:
        self._setup_locked_stage4()
        bad_manifest = (
            "# 04_evidence_manifest.md\n"
            "| EV-ID | Claim | Source | Verifiable Locator | Caveats |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "| EV-001 | Temp | Paper | TBD | None |\n"
            "| EV-002 | Gate | Lab | LN-1 | None |\n"
        )
        (self.run_dir / "04_evidence_manifest.md").write_text(bad_manifest, encoding="utf-8")
        rc, out, _ = _run_cli(GATE_GUARD, ["audit-stage", "--run-dir", str(self.run_dir), "--stage", "4", "--json"])
        self.assertEqual(rc, 2)
        self.assertIn("EMPTY_EVIDENCE_LOCATOR", {f["code"] for f in out["findings"]})

    def test_audit_stage4_manifest_escaped_pipes_preserve_columns(self) -> None:
        self._setup_locked_stage4()
        manifest_with_escaped_pipes = (
            "# 04_evidence_manifest.md\n"
            "| EV-ID | Claim/Parameter | Source Type | Verifiable Locator (DOI / File:Line / LabNote ID) | Scope & Caveats |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            r"| EV-001 | Anneal 120 C \| 20 min | Paper | DOI:10.1038/x \| [[smith2024]] \| LN-01 | PEDOT:PSS |" + "\n"
            r"| EV-002 | Gate -0.6 V \| +0.6 V | Lab Note | LN-20261101-01 \| data/sweep.csv:L1-L20 | 100 mM NaCl |" + "\n"
        )
        (self.run_dir / "04_evidence_manifest.md").write_text(manifest_with_escaped_pipes, encoding="utf-8")
        rc, out, _ = _run_cli(GATE_GUARD, ["audit-stage", "--run-dir", str(self.run_dir), "--stage", "4", "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(out["critical_count"], 0)

        # Verify parser preserves exact 5 cells and unescaped locator (and detects TBD in col 4 even when col 2 has \|)
        sys.path.insert(0, str(SCRIPTS_DIR))
        try:
            import gate_guard as gg

            entries, _, _ = gg._parse_evidence_manifest(manifest_with_escaped_pipes)
            self.assertEqual(len(entries["EV-001"]["cells"]), 5)
            self.assertEqual(entries["EV-001"]["cells"][1], "Anneal 120 C | 20 min")
            self.assertEqual(entries["EV-001"]["locator"], "DOI:10.1038/x | [[smith2024]] | LN-01")
        finally:
            sys.path.pop(0)

        # Escaped pipe in col 2 MUST NOT shift TBD out of col 4
        shifted_bad_manifest = (
            "# 04_evidence_manifest.md\n"
            "| EV-ID | Claim/Parameter | Source Type | Verifiable Locator | Scope & Caveats |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            r"| EV-001 | Param A \| Param B | Paper | TBD | None |" + "\n"
            "| EV-002 | Gate | Lab | LN-1 | None |\n"
        )
        (self.run_dir / "04_evidence_manifest.md").write_text(shifted_bad_manifest, encoding="utf-8")
        rc2, out2, _ = _run_cli(GATE_GUARD, ["audit-stage", "--run-dir", str(self.run_dir), "--stage", "4", "--json"])
        self.assertEqual(rc2, 2)
        self.assertIn("EMPTY_EVIDENCE_LOCATOR", {f["code"] for f in out2["findings"]})

    def test_check_verdict_pass_override_and_round_cap(self) -> None:
        self._setup_locked_stage4()
        vpath = self.run_dir / "05_judge_verdict.json"

        # 1. Legitimate PASS with minor_count=2
        vpath.write_text(json.dumps(_valid_verdict_dict(verdict="PASS", minor_count=2)), encoding="utf-8")
        rc, out, _ = _run_cli(
            GATE_GUARD, ["check-verdict", "--run-dir", str(self.run_dir), "--verdict-json", str(vpath)]
        )
        self.assertEqual(rc, 0)
        self.assertEqual(out["final_verdict"], "PASS")
        self.assertFalse(out["overridden"])

        # 2. Soft PASS with minor_count=3 (>2) on round 1 -> overridden to CONDITIONAL_REVISE (exit 1)
        vpath.write_text(json.dumps(_valid_verdict_dict(verdict="PASS", round_num=1, minor_count=3)), encoding="utf-8")
        rc_m, out_m, _ = _run_cli(
            GATE_GUARD,
            ["check-verdict", "--run-dir", str(self.run_dir), "--verdict-json", str(vpath), "--bump-round"],
        )
        self.assertEqual(rc_m, 1)
        self.assertTrue(out_m["overridden"])
        self.assertEqual(out_m["final_verdict"], "CONDITIONAL_REVISE")
        self.assertFalse(out_m["escalate_to_stage_2"])
        lock_state = json.loads((self.run_dir / ".contract.sha256").read_text(encoding="utf-8"))
        self.assertEqual(lock_state["veto_round"], 1)

        # 3. Round 2 with soft PASS + Stage 4 unresolved [LITERATURE-NEEDED] -> forced REJECT + escalate_to_stage_2
        (self.run_dir / "04_candidate_protocol.md").write_text(
            _valid_candidate_text() + "\n- Missing [LITERATURE-NEEDED]\n", encoding="utf-8"
        )
        vpath.write_text(json.dumps(_valid_verdict_dict(verdict="PASS", round_num=2, minor_count=0)), encoding="utf-8")
        rc_r, out_r, _ = _run_cli(
            GATE_GUARD,
            ["check-verdict", "--run-dir", str(self.run_dir), "--verdict-json", str(vpath), "--bump-round"],
        )
        self.assertEqual(rc_r, 2)
        self.assertTrue(out_r["overridden"])
        self.assertEqual(out_r["final_verdict"], "REJECT")
        self.assertTrue(out_r["escalate_to_stage_2"])
        lock_state2 = json.loads((self.run_dir / ".contract.sha256").read_text(encoding="utf-8"))
        self.assertEqual(lock_state2["veto_round"], 2)

    def test_check_verdict_tampered_contract_blocks_pass(self) -> None:
        self._setup_locked_stage4()
        cpath = self.run_dir / "02_boundary_contract.md"
        cpath.write_text(cpath.read_text(encoding="utf-8") + "\nTampered!\n", encoding="utf-8")
        vpath = self.run_dir / "05_judge_verdict.json"
        vpath.write_text(json.dumps(_valid_verdict_dict(verdict="PASS", round_num=1)), encoding="utf-8")

        rc, out, _ = _run_cli(
            GATE_GUARD, ["check-verdict", "--run-dir", str(self.run_dir), "--verdict-json", str(vpath)]
        )
        self.assertEqual(rc, 1)
        self.assertTrue(out["overridden"])
        self.assertEqual(out["final_verdict"], "CONDITIONAL_REVISE")
        self.assertFalse(out["mechanical_audit_passed"])

    def test_check_verdict_schema_validation_error(self) -> None:
        self._setup_locked_stage4()
        vpath = self.run_dir / "05_judge_verdict.json"
        vpath.write_text(json.dumps({"verdict": "PASS"}), encoding="utf-8")
        rc, out, _ = _run_cli(
            GATE_GUARD, ["check-verdict", "--run-dir", str(self.run_dir), "--verdict-json", str(vpath)]
        )
        self.assertEqual(rc, 2)
        self.assertEqual(out["code"], "VERDICT_SCHEMA_ERROR")

    def test_audit_stage5_integrated(self) -> None:
        self._setup_locked_stage4()
        vpath = self.run_dir / "05_judge_verdict.json"
        vpath.write_text(json.dumps(_valid_verdict_dict(verdict="PASS", round_num=1)), encoding="utf-8")
        rc, out, _ = _run_cli(GATE_GUARD, ["audit-stage", "--run-dir", str(self.run_dir), "--stage", "5", "--json"])
        self.assertEqual(rc, 0)
        self.assertTrue(out["passed"])


class TestSciAudit(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_fingerprint_detects_tokens_and_respects_ignore_and_exclude(self) -> None:
        clean = self.root / "clean.md"
        clean.write_text("# Clean Protocol\nTemperature: 25 C.\n", encoding="utf-8")
        rc0, out0, _ = _run_cli(SCI_AUDIT, ["--target", str(clean), "--checks", "fingerprint", "--json"])
        self.assertEqual(rc0, 0)
        self.assertEqual(out0["critical_count"], 0)

        # Construct forbidden fingerprint lines cleanly inside test fixture
        dirty = self.root / "dirty.py"
        dirty.write_text(
            "# " + "Generated by " + "AI\n"
            "tool_a = '" + "Anti" + "gravity'\n"
            "tool_c = '" + "Clau" + "de'\n"
            "tool_g = '" + "Gem" + "ini'\n"
            "tool_cg = '" + "Chat" + "GPT'\n"
            "tool_oa = '" + "Open" + "AI'\n"
            "cfg = '~/" + "." + "gem" + "ini/config'\n",
            encoding="utf-8",
        )
        # Put a dirty file inside .git and __pycache__ (must be ignored automatically)
        git_dir = self.root / ".git"
        git_dir.mkdir()
        (git_dir / "COMMIT_EDITMSG").write_text("Open" + "AI\n", encoding="utf-8")
        pc_dir = self.root / "__pycache__"
        pc_dir.mkdir()
        (pc_dir / "leak.txt").write_text("Clau" + "de\n", encoding="utf-8")

        rc1, out1, _ = _run_cli(SCI_AUDIT, ["--target", str(self.root), "--checks", "fingerprint", "--json"])
        self.assertEqual(rc1, 2)
        self.assertGreaterEqual(out1["critical_count"], 7)
        for f in out1["findings"]:
            self.assertNotIn(".git", f["location"])
            self.assertNotIn("__pycache__", f["location"])

        # Excluding dirty.py should make the directory pass
        rc2, out2, _ = _run_cli(
            SCI_AUDIT,
            ["--target", str(self.root), "--checks", "fingerprint", "--exclude", "dirty.py", "--json"],
        )
        self.assertEqual(rc2, 0)
        self.assertEqual(out2["critical_count"], 0)

    def test_scripts_dir_passes_fingerprint_self_audit(self) -> None:
        rc, out, _ = _run_cli(SCI_AUDIT, ["--target", str(SCRIPTS_DIR), "--checks", "fingerprint", "--json"])
        self.assertEqual(rc, 0, msg=f"Unexpected fingerprint findings in scripts/: {out}")
        self.assertEqual(out["critical_count"], 0)

    def test_coreldraw_pdf_fonts(self) -> None:
        good_pdf = self.root / "good.pdf"
        good_pdf.write_bytes(
            b"%PDF-1.4\n1 0 obj << /Type /Font /BaseFont /Arial >> endobj\n"
            b"2 0 obj << /Type /Font /BaseFont /ABCDEF+ArialMT >> endobj\n"
            b"3 0 obj << /Type /Font /BaseFont /XYZABC+Arial-BoldMT >> endobj\n%%EOF\n"
        )
        rc0, out0, _ = _run_cli(SCI_AUDIT, ["--target", str(good_pdf), "--checks", "coreldraw-pdf", "--json"])
        self.assertEqual(rc0, 0)
        self.assertEqual(out0["critical_count"], 0)

        # Bad fonts: CMR10, Helvetica, Arial-ItalicMT, Type3, and compressed Nimbus
        compressed = zlib.compress(b"<< /Type /Font /BaseFont /NimbusSanL-Regu >>")
        bad_pdf = self.root / "bad.pdf"
        bad_pdf.write_bytes(
            b"%PDF-1.4\n"
            b"1 0 obj << /Type /Font /BaseFont /CMR10 >> endobj\n"
            b"2 0 obj << /Type /Font /BaseFont /Helvetica >> endobj\n"
            b"3 0 obj << /Type /Font /BaseFont /Arial-ItalicMT >> endobj\n"
            b"4 0 obj << /Type /Font /Subtype /Type3 >> endobj\n"
            b"5 0 obj << /Filter /FlateDecode >>\nstream\n"
            + compressed
            + b"\nendstream\nendobj\n%%EOF\n"
        )
        rc1, out1, _ = _run_cli(SCI_AUDIT, ["--target", str(bad_pdf), "--checks", "coreldraw-pdf", "--json"])
        self.assertEqual(rc1, 2)
        codes = {f["code"] for f in out1["findings"]}
        self.assertIn("PDF_FORBIDDEN_FONT", codes)
        self.assertIn("PDF_FORBIDDEN_ITALIC_FONT", codes)
        self.assertIn("PDF_TYPE3_FONT", codes)
        self.assertGreaterEqual(out1["critical_count"], 5)

        # MATLAB provenance PDF (UTF-16BE /Creator): upright Helvetica allowed, oblique/non-Helvetica blocked
        matlab_creator_u16 = b"\xfe\xff" + "MATLAB, The MathWorks, Inc. R2025b".encode("utf-16-be")
        matlab_good = self.root / "matlab_good.pdf"
        matlab_good.write_bytes(
            b"%PDF-1.4\n1 0 obj << /Creator (" + matlab_creator_u16 + b") >> endobj\n"
            b"2 0 obj << /Type /Font /BaseFont /Helvetica >> endobj\n"
            b"3 0 obj << /Type /Font /BaseFont /Helvetica-Bold >> endobj\n%%EOF\n"
        )
        rc_m0, out_m0, _ = _run_cli(SCI_AUDIT, ["--target", str(matlab_good), "--checks", "coreldraw-pdf", "--json"])
        self.assertEqual(rc_m0, 0, msg=f"Unexpected MATLAB PDF failure: {out_m0}")
        self.assertEqual(out_m0["critical_count"], 0)

        matlab_bad = self.root / "matlab_bad.pdf"
        matlab_bad.write_bytes(
            b"%PDF-1.4\n1 0 obj << /Creator (MATLAB R2025b) >> endobj\n"
            b"2 0 obj << /Type /Font /BaseFont /Helvetica-Oblique >> endobj\n"
            b"3 0 obj << /Type /Font /BaseFont /Times-Roman >> endobj\n%%EOF\n"
        )
        rc_m1, out_m1, _ = _run_cli(SCI_AUDIT, ["--target", str(matlab_bad), "--checks", "coreldraw-pdf", "--json"])
        self.assertEqual(rc_m1, 2)
        m_codes = {f["code"] for f in out_m1["findings"]}
        self.assertIn("PDF_FORBIDDEN_ITALIC_FONT", m_codes)
        self.assertIn("PDF_NON_HELVETICA_FONT", m_codes)

    def test_coreldraw_svg_checks(self) -> None:
        good_svg = self.root / "good.svg"
        good_svg.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">\n'
            '  <path d="M 0 0 L 50 50" stroke="#000000" fill="none"/>\n'
            '  <text x="10" y="20" font-family="Arial" font-style="normal">Infinity info</text>\n'
            "</svg>\n",
            encoding="utf-8",
        )
        rc0, out0, _ = _run_cli(SCI_AUDIT, ["--target", str(good_svg), "--checks", "coreldraw-svg", "--json"])
        self.assertEqual(rc0, 0)
        self.assertEqual(out0["critical_count"], 0)

        bad_svg = self.root / "bad.svg"
        bad_svg.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">\n'
            "  <defs>\n"
            '    <linearGradient id="g1"><stop offset="0%" stop-color="#fff"/></linearGradient>\n'
            '    <marker id="m1"/><clipPath id="c1"/><mask id="mk1"/><filter id="f1"/><symbol id="s1"/>\n'
            "  </defs>\n"
            '  <use href="#s1"/>\n'
            '  <path d="M 0 NaN L inf 20" stroke="url(#g1)" fill="none"/>\n'
            '  <circle cx="1.5+2j" cy="10" r="5" fill="url(#g1)" fill-opacity="0.5"/>\n'
            '  <text x="5" y="10" font-style="italic">Italic</text>\n'
            '  <text x="5" y="20" style="font-style: oblique; fill: #000;">Oblique</text>\n'
            "</svg>\n",
            encoding="utf-8",
        )
        rc1, out1, _ = _run_cli(SCI_AUDIT, ["--target", str(bad_svg), "--checks", "coreldraw-svg", "--json"])
        self.assertEqual(rc1, 2)
        codes = {f["code"] for f in out1["findings"]}
        self.assertIn("SVG_FORBIDDEN_ELEMENT", codes)
        self.assertIn("SVG_INVALID_COORDINATE", codes)
        self.assertIn("SVG_FORBIDDEN_FONT_STYLE", codes)
        self.assertIn("SVG_GRADIENT_STROKE", codes)
        self.assertIn("SVG_GRADIENT_FILL_OPACITY_CONFLICT", codes)

        # Verify <image>, <pattern>, <style>, and clip-path attribute gaps are closed
        gap_svg = self.root / "gap.svg"
        gap_svg.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">\n'
            '  <defs><pattern id="p1" width="4" height="4"><rect width="2" height="2"/></pattern></defs>\n'
            '  <style>.a { fill: #333; }</style>\n'
            '  <image x="0" y="0" width="10" height="10" href="data:image/png;base64,AA=="/>\n'
            '  <rect x="0" y="0" width="20" height="20" clip-path="url(#c1)" fill="#ccc"/>\n'
            "</svg>\n",
            encoding="utf-8",
        )
        rc2, out2, _ = _run_cli(SCI_AUDIT, ["--target", str(gap_svg), "--checks", "coreldraw-svg", "--json"])
        self.assertEqual(rc2, 2)
        gap_msgs = " ".join(f["message"] for f in out2["findings"])
        self.assertIn("<pattern>", gap_msgs)
        self.assertIn("<style>", gap_msgs)
        self.assertIn("<image>", gap_msgs)
        self.assertIn("clip-path", gap_msgs)
        self.assertIn("SVG_FORBIDDEN_ATTRIBUTE", {f["code"] for f in out2["findings"]})

    def test_zotero_cite_present_missing_and_strict(self) -> None:
        doc = self.root / "manuscript.md"
        doc.write_text("Prior OECT benchmark [[smith2024oect]] and [[wang2025bio|Wang 2025]].\n", encoding="utf-8")
        lib = self.root / "library.json"
        lib.write_text(
            json.dumps(
                [
                    {"id": "smith2024oect", "citation-key": "smith2024oect"},
                    {"id": "wang2025bio", "citationKey": "wang2025bio"},
                ]
            ),
            encoding="utf-8",
        )

        # Happy path
        rc0, out0, _ = _run_cli(
            SCI_AUDIT,
            ["--target", str(doc), "--checks", "zotero-cite", "--zotero-lib", str(lib), "--json"],
        )
        self.assertEqual(rc0, 0)
        self.assertEqual(out0["critical_count"], 0)

        # Missing citekey
        doc.write_text("Known [[smith2024oect]] and fake [[ghost2099fake]].\n", encoding="utf-8")
        rc1, out1, _ = _run_cli(
            SCI_AUDIT,
            ["--target", str(doc), "--checks", "zotero-cite", "--zotero-lib", str(lib), "--json"],
        )
        self.assertEqual(rc1, 2)
        self.assertEqual(out1["findings"][0]["code"], "ZOTERO_CITEKEY_MISSING")

        # Missing library.json -> SKIPPED by default (exit 0), CRITICAL with --strict-zotero (exit 2)
        missing_lib = self.root / "does_not_exist.json"
        rc_skip, out_skip, _ = _run_cli(
            SCI_AUDIT,
            ["--target", str(doc), "--checks", "zotero-cite", "--zotero-lib", str(missing_lib), "--json"],
        )
        self.assertEqual(rc_skip, 0)
        self.assertIn("zotero-cite", out_skip["skipped_checks"])

        rc_strict, out_strict, _ = _run_cli(
            SCI_AUDIT,
            [
                "--target",
                str(doc),
                "--checks",
                "zotero-cite",
                "--zotero-lib",
                str(missing_lib),
                "--strict-zotero",
                "--json",
            ],
        )
        self.assertEqual(rc_strict, 2)
        self.assertEqual(out_strict["findings"][0]["code"], "ZOTERO_LIB_MISSING")

    def test_hygiene_detects_sidecars_locks_and_forbidden_agent_files(self) -> None:
        ws = self.root / "lab_repo"
        ws.mkdir()
        (ws / "notes.md").write_text("Clean notes.\n", encoding="utf-8")
        rc0, out0, _ = _run_cli(SCI_AUDIT, ["--target", str(ws), "--checks", "hygiene", "--json"])
        self.assertEqual(rc0, 0)
        self.assertEqual(out0["critical_count"], 0)

        (ws / "._notes.md").write_bytes(b"\x00\x05\x16\x07")
        (ws / "~$draft.docx").write_bytes(b"lock")
        (ws / ("GEM" + "INI.md")).write_text("forbidden\n", encoding="utf-8")
        (ws / ("." + "agents")).mkdir()

        rc1, out1, _ = _run_cli(SCI_AUDIT, ["--target", str(ws), "--checks", "hygiene", "--json"])
        self.assertEqual(rc1, 2)
        codes = {f["code"] for f in out1["findings"]}
        self.assertEqual(
            codes,
            {
                "HYGIENE_MACOS_SIDECAR",
                "HYGIENE_OFFICE_LOCKFILE",
                "HYGIENE_FORBIDDEN_AGENT_DOC",
                "HYGIENE_FORBIDDEN_AGENTS_DIR",
            },
        )

    def test_all_checks_and_invalid_check_token(self) -> None:
        ws = self.root / "mixed"
        ws.mkdir()
        (ws / "clean.md").write_text("# OK\nNo issues.\n", encoding="utf-8")
        rc_ok, out_ok, _ = _run_cli(
            SCI_AUDIT,
            [
                "--target",
                str(ws),
                "--checks",
                "all",
                "--zotero-lib",
                str(self.root / "missing.json"),
                "--json",
            ],
        )
        self.assertEqual(rc_ok, 0)
        self.assertEqual(out_ok["critical_count"], 0)

        rc_bad, out_bad, _ = _run_cli(
            SCI_AUDIT, ["--target", str(ws), "--checks", "bogus-check", "--json"]
        )
        self.assertEqual(rc_bad, 2)
        self.assertEqual(out_bad["findings"][0]["code"], "INVALID_CHECK_NAME")


class TestWorkflowAndStaticIntegrity(unittest.TestCase):
    def test_py_compile_cli_scripts(self) -> None:
        for script in (GATE_GUARD, SCI_AUDIT, Path(__file__).resolve()):
            py_compile.compile(str(script), doraise=True)

    def test_workflow_scripts_parse_with_top_level_await(self) -> None:
        for wf in WF_FILES:
            source = wf.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(wf))
            self.assertIsInstance(tree, ast.Module)
            compile(source, str(wf), "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)

    def test_zero_hardcoded_hidden_config_paths_in_scripts(self) -> None:
        forbidden_sub = "." + "gem" + "ini"
        for py_file in sorted(SCRIPTS_DIR.glob("*.py")):
            text = py_file.read_text(encoding="utf-8")
            self.assertNotIn(
                forbidden_sub,
                text,
                msg=f"Hardcoded config directory token found in {py_file.name}",
            )
            self.assertNotIn(
                "/Users/",
                text,
                msg=f"Hardcoded user path found in {py_file.name}",
            )

    def test_verdict_schema_parity(self) -> None:
        schema_file = PLUGIN_ROOT / "references" / "05_judge_verdict_schema.json"
        if schema_file.is_file():
            ref_schema = json.loads(schema_file.read_text(encoding="utf-8"))
            ref_required = set(ref_schema["required"])
            ref_dims = set(ref_schema["properties"]["dimensions"]["required"])
            ref_defect_keys = set(ref_schema["properties"]["defects"]["items"]["required"])

            sys.path.insert(0, str(SCRIPTS_DIR))
            try:
                import gate_guard as gg

                self.assertEqual(set(gg.REQUIRED_VERDICT_KEYS), ref_required)
                self.assertEqual(set(gg.REQUIRED_DIMENSIONS), ref_dims)
                self.assertEqual(set(gg.REQUIRED_DEFECT_KEYS), ref_defect_keys)
            finally:
                sys.path.pop(0)

            wf5_tree = ast.parse((SCRIPTS_DIR / "wf_stage5_judge.py").read_text(encoding="utf-8"))
            wf5_schema = None
            for node in wf5_tree.body:
                if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", None) == "VERDICT_SCHEMA":
                    wf5_schema = ast.literal_eval(node.value)
                    break
            self.assertIsNotNone(wf5_schema)
            assert wf5_schema is not None
            self.assertEqual(set(wf5_schema["required"]), ref_required)
            self.assertEqual(set(wf5_schema["properties"]["dimensions"]["required"]), ref_dims)
            self.assertEqual(set(wf5_schema["properties"]["defects"]["items"]["required"]), ref_defect_keys)

    def test_gate_guard_fail_open_warning_and_extra_blacklist_term(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "prose_only_run"
            run_dir.mkdir()
            (run_dir / "02_boundary_contract.md").write_text(
                "# 02_boundary_contract.md — Frozen Boundary Contract\n\n"
                "## Table 1: Hard Constraints\n| ID | Req |\n| :--- | :--- |\n| HC-1 | Lock |\n\n"
                "## Table 2: Controls & Anti-Artifact Redlines\n| ID | Req |\n| :--- | :--- |\n| AR-1 | Control |\n\n"
                "## Table 3: Quantitative Acceptance Criteria (Go/No-Go)\n| ID | Req |\n| :--- | :--- |\n| AC-1 | Pass |\n\n"
                "## Table 4: Do-Not-Do Blacklist\n"
                "- **DO-NOT-1**: Never call `ForbiddenTokenXYZ` in the final deliverable.\n",
                encoding="utf-8",
            )
            rc_lock, _, _ = _run_cli(GATE_GUARD, ["lock-contract", "--run-dir", str(run_dir), "--max-veto", "2"])
            self.assertEqual(rc_lock, 0)
            (run_dir / "04_evidence_manifest.md").write_text(
                "| EV-ID | Claim | Source | Verifiable Locator | Scope |\n"
                "| :--- | :--- | :--- | :--- | :--- |\n"
                "| EV-001 | Clean step | Local | file.py:L1 | ok |\n",
                encoding="utf-8",
            )
            (run_dir / "04_candidate_protocol.md").write_text(
                "# Candidate\nSafe step [VERIFIED: EV-001].\n",
                encoding="utf-8",
            )
            # 1. Without --blacklist-term on prose-only DO-NOT contract -> deterministic MINOR warning (no silent fail-open)
            rc_warn, out_warn, _ = _run_cli(
                GATE_GUARD, ["audit-stage", "--run-dir", str(run_dir), "--stage", "4", "--json"]
            )
            self.assertEqual(rc_warn, 0)
            self.assertEqual(out_warn["critical_count"], 0)
            self.assertGreaterEqual(out_warn["minor_count"], 1)
            self.assertIn("BLACKLIST_NO_MACHINE_TERMS", {f["code"] for f in out_warn["findings"]})

            # 2. With --blacklist-term on clean candidate -> 0 critical, 0 minor, term actively checked
            rc_clean, out_clean, _ = _run_cli(
                GATE_GUARD,
                [
                    "audit-stage",
                    "--run-dir",
                    str(run_dir),
                    "--stage",
                    "4",
                    "--blacklist-term",
                    "ForbiddenTokenXYZ",
                    "--json",
                ],
            )
            self.assertEqual(rc_clean, 0)
            self.assertEqual(out_clean["critical_count"], 0)
            self.assertEqual(out_clean["minor_count"], 0)
            self.assertIn("ForbiddenTokenXYZ", out_clean["blacklist_terms_checked"])

            # 3. With --blacklist-term when leaked -> CRITICAL BLACKLIST_LEAK (exit 2)
            (run_dir / "04_candidate_protocol.md").write_text(
                "# Candidate\nLeaked ForbiddenTokenXYZ step [VERIFIED: EV-001].\n",
                encoding="utf-8",
            )
            rc_leak, out_leak, _ = _run_cli(
                GATE_GUARD,
                [
                    "audit-stage",
                    "--run-dir",
                    str(run_dir),
                    "--stage",
                    "4",
                    "--blacklist-term",
                    "ForbiddenTokenXYZ",
                    "--json",
                ],
            )
            self.assertEqual(rc_leak, 2)
            self.assertIn("BLACKLIST_LEAK", {f["code"] for f in out_leak["findings"]})

    def test_plugin_relative_markdown_links_resolve(self) -> None:
        md_files = (
            sorted((PLUGIN_ROOT / "skills").glob("proto-*/SKILL.md"))
            + [PLUGIN_ROOT / "README.md"]
            + sorted((PLUGIN_ROOT / "references").glob("*.md"))
        )
        self.assertGreaterEqual(len(md_files), 7)
        link_re = re.compile(r"\[[^\]]+\]\(([^)#\s]+)(?:#[^)]+)?\)")
        checked = 0
        for md_path in md_files:
            text = md_path.read_text(encoding="utf-8")
            for match in link_re.finditer(text):
                href = match.group(1)
                if href.startswith(("http://", "https://", "mailto:", "file://", "customization://")):
                    continue
                target = (md_path.parent / href).resolve()
                self.assertTrue(
                    target.exists(),
                    msg=f"Broken relative link '{href}' in {md_path} -> {target}",
                )
                checked += 1
        self.assertGreater(checked, 0)

    def test_plugin_skill_cli_flags_match_help(self) -> None:
        def _extract_flags(help_text: str) -> set:
            return set(re.findall(r"--[a-z][a-z0-9-]*", help_text))

        gg_subcommands = ("init", "lock-contract", "verify-lock", "audit-stage", "check-verdict")
        gg_flags: Dict[str, set] = {}
        for subcmd in gg_subcommands:
            proc = subprocess.run(
                [sys.executable, str(GATE_GUARD), subcmd, "--help"],
                capture_output=True,
                text=True,
                check=True,
            )
            gg_flags[subcmd] = _extract_flags(proc.stdout)

        sci_proc = subprocess.run(
            [sys.executable, str(SCI_AUDIT), "--help"],
            capture_output=True,
            text=True,
            check=True,
        )
        sci_flags = _extract_flags(sci_proc.stdout)

        top_skills = sorted((PLUGIN_ROOT / "skills").glob("proto-*/SKILL.md"))
        stage_refs = sorted((PLUGIN_ROOT / "references").glob("stage*_*.md"))
        self.assertEqual(len(top_skills), 1)
        self.assertEqual(len(stage_refs), 5)
        skill_files = top_skills + stage_refs
        gg_checked = 0
        sci_checked = 0
        for sk in skill_files:
            for line_no, line in enumerate(sk.read_text(encoding="utf-8").splitlines(), start=1):
                gm = re.search(r"gate_guard\.py\s+([a-z-]+)(.*)", line)
                if gm:
                    subcmd = gm.group(1)
                    self.assertIn(
                        subcmd,
                        gg_flags,
                        msg=f"Unknown gate_guard.py subcommand '{subcmd}' at {sk.name}:{line_no}",
                    )
                    for flag in re.findall(r"--[a-z][a-z0-9-]*", gm.group(2)):
                        self.assertIn(
                            flag,
                            gg_flags[subcmd],
                            msg=f"Unknown flag '{flag}' for gate_guard.py {subcmd} at {sk.name}:{line_no}",
                        )
                    gg_checked += 1
                sm = re.search(r"sci_audit\.py\s+(.*)", line)
                if sm:
                    for flag in re.findall(r"--[a-z][a-z0-9-]*", sm.group(1)):
                        self.assertIn(
                            flag,
                            sci_flags,
                            msg=f"Unknown flag '{flag}' for sci_audit.py at {sk.name}:{line_no}",
                        )
                    sci_checked += 1
        self.assertGreater(gg_checked, 0)
        self.assertGreater(sci_checked, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
