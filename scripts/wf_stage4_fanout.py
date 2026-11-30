#!/usr/bin/env python3
"""Stage 4 Track B1 Deterministic Parallel Fan-Out workflow script.

Intended for execution via the ``run_workflow`` tool. Uses only standard
library modules plus documented workflow primitives (phase, agent, parallel,
log, args).

Expected ``args`` keys:
  - run_dir (str, required): Protocol run directory containing locked 02_boundary_contract.md.
  - tasks (list[dict], required): Orthogonal task specs, each containing:
      {
        "id": "task-1",
        "role": "Module Author",
        "focus": "Concrete orthogonal scope",
        "output_path": "<optional path to write content>",
        "allowed_inputs": ["<path1>", "<path2>"]
      }
  - scripts_dir (str, optional): Directory containing gate_guard.py (auto-resolved from __file__).
  - default_type_name (str, optional): Agent type_name for workers (default: "research").
"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List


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


def _read_bounded(path: Path, max_chars: int = 32000) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    if len(text) > max_chars:
        return text[:max_chars] + f"\n\n[TRUNCATED: {len(text) - max_chars} chars omitted]"
    return text


TASK_RESULT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["task_id", "status", "claims", "pilot_items", "content"],
    "properties": {
        "task_id": {"type": "string"},
        "status": {"type": "string", "enum": ["OK", "PARTIAL", "BLOCKED", "ERROR"]},
        "claims": {
            "type": "array",
            "description": "Verifiable claims ready for Coordinator integration into 04_evidence_manifest.md.",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["ev_id", "claim", "source_type", "locator", "caveats"],
                "properties": {
                    "ev_id": {"type": "string"},
                    "claim": {"type": "string"},
                    "source_type": {"type": "string"},
                    "locator": {"type": "string"},
                    "caveats": {"type": "string"},
                },
            },
        },
        "pilot_items": {
            "type": "array",
            "description": "Parameters downgraded to [PILOT-NEEDED: <range>] because no verifiable source existed.",
            "items": {"type": "string"},
        },
        "content": {
            "type": "string",
            "description": "Complete drafted protocol module content with zero [LITERATURE-NEEDED] tags remaining.",
        },
    },
}


phase("Stage 4 (Track B1): Verify Frozen Contract Lock")
if "run_dir" not in args or not str(args["run_dir"]).strip():
    raise ValueError("Missing required workflow arg: args['run_dir']")
tasks = args.get("tasks")
if not isinstance(tasks, list) or not tasks:
    raise ValueError("Missing or empty required workflow arg: args['tasks']")

run_dir = Path(str(args["run_dir"])).expanduser().resolve()
scripts_dir = _resolve_scripts_dir(args)
gate_guard = scripts_dir / "gate_guard.py"

lock_proc = subprocess.run(
    [sys.executable, str(gate_guard), "verify-lock", "--run-dir", str(run_dir)],
    capture_output=True,
    text=True,
    check=False,
)
try:
    lock_payload = json.loads(lock_proc.stdout)
except json.JSONDecodeError:
    lock_payload = {"ok": False, "code": "CONTRACT_TAMPERED", "raw_stdout": lock_proc.stdout}

if lock_proc.returncode != 0:
    log(f"[CRITICAL] verify-lock failed: {lock_payload}")
    print(json.dumps({"status": "ABORTED", "lock": lock_payload}, indent=2, ensure_ascii=False))
    raise RuntimeError(
        f"CONTRACT_TAMPERED: verify-lock exited {lock_proc.returncode}; Stage 4 fan-out aborted."
    )

contract_path = run_dir / "02_boundary_contract.md"
contract_text = _read_bounded(contract_path, 32000)
default_type_name = str(args.get("default_type_name", "research"))
log(f"Contract lock verified ({lock_payload.get('sha256', '')[:12]}...); dispatching {len(tasks)} task(s).")


phase("Stage 4 (Track B1): Parallel Orthogonal Task Fan-Out")


async def _run_task(task: Dict[str, Any]) -> Dict[str, Any]:
    task_id = str(task.get("id", "unnamed-task"))
    role = str(task.get("role", f"Stage 4 Worker ({task_id})"))
    focus = str(task.get("focus", "")).strip()
    allowed_inputs = task.get("allowed_inputs") or []
    output_path_raw = task.get("output_path")
    worker_type = str(task.get("type_name", default_type_name))
    worker_model = task.get("model")

    try:
        input_sections: List[str] = []
        seen_paths = {contract_path.resolve()}
        for raw_in in allowed_inputs:
            in_path = Path(str(raw_in)).expanduser()
            if not in_path.is_absolute():
                in_path = (run_dir / in_path).resolve()
            else:
                in_path = in_path.resolve()
            if in_path in seen_paths:
                continue
            seen_paths.add(in_path)
            if in_path.is_file():
                input_sections.append(
                    f"### Allowed Input: {in_path.name}\n\n{_read_bounded(in_path, 28000)}"
                )
            else:
                input_sections.append(f"### Allowed Input: {in_path.name}\n\n[MISSING FILE]")

        extra_inputs_md = "\n\n---\n\n".join(input_sections) if input_sections else "(None beyond frozen contract)"
        prompt = (
            f"You are a cold-start Stage 4 Track B1 specialist worker.\n"
            f"- Task ID: {task_id}\n"
            f"- Role: {role}\n"
            f"- Exclusive Focus: {focus}\n\n"
            "STRICT INTEGRITY RULES:\n"
            "1. Comply 100% with the frozen 02_boundary_contract.md below (Hard Constraints, Controls, Acceptance Criteria, Do-Not-Do Blacklist).\n"
            "2. ZERO [LITERATURE-NEEDED] tags may remain in your output `content`.\n"
            "3. Tag every key parameter with either `[VERIFIED: EV-xxx]` (paired with a concrete verifiable locator in `claims[]`) "
            "or `[PILOT-NEEDED: <bounded_range>]` (listed in `pilot_items[]`).\n"
            "4. Never fabricate DOIs, citations, or fake precision. Never touch files outside your assigned scope.\n"
            "5. Return valid JSON matching the schema via finish.\n\n"
            f"## Frozen Boundary Contract (02_boundary_contract.md)\n\n{contract_text}\n\n"
            f"## Allowed Task Inputs\n\n{extra_inputs_md}\n"
        )

        agent_kwargs: Dict[str, Any] = {
            "schema": TASK_RESULT_SCHEMA,
            "role": role,
            "type_name": worker_type,
        }
        if worker_model:
            agent_kwargs["model"] = worker_model

        res = await agent(prompt, **agent_kwargs)
        result = dict(res)
        result["task_id"] = task_id

        if output_path_raw and result.get("content"):
            out_path = Path(str(output_path_raw)).expanduser()
            if not out_path.is_absolute():
                out_path = (run_dir / out_path).resolve()
            else:
                out_path = out_path.resolve()
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(str(result["content"]), encoding="utf-8")
            result["written_output_path"] = str(out_path)
            log(f"[{task_id}] Wrote output to {out_path}")
        else:
            log(f"[{task_id}] Completed with status={result.get('status')}")

        return result
    except Exception as exc:
        log(f"[ERROR] Branch '{task_id}' failed cleanly without cancelling siblings: {exc}")
        return {
            "task_id": task_id,
            "status": "ERROR",
            "error": str(exc),
            "claims": [],
            "pilot_items": [],
            "content": "",
        }


branch_results = await parallel(tasks, _run_task)


phase("Stage 4 (Track B1): Aggregate Fan-Out Summary")
succeeded = [r for r in branch_results if r.get("status") in ("OK", "PARTIAL")]
failed = [r for r in branch_results if r.get("status") in ("BLOCKED", "ERROR")]
all_claims: List[Dict[str, Any]] = []
all_pilots: List[str] = []
for r in branch_results:
    all_claims.extend(r.get("claims", []))
    all_pilots.extend(r.get("pilot_items", []))

summary = {
    "status": "OK" if not failed else ("PARTIAL" if succeeded else "FAILED"),
    "run_dir": str(run_dir),
    "contract_sha256": lock_payload.get("sha256"),
    "tasks_total": len(tasks),
    "tasks_succeeded": len(succeeded),
    "tasks_failed": len(failed),
    "failed_task_ids": [r.get("task_id") for r in failed],
    "total_claims": len(all_claims),
    "total_pilot_items": len(all_pilots),
    "results": [
        {
            "task_id": r.get("task_id"),
            "status": r.get("status"),
            "written_output_path": r.get("written_output_path"),
            "claim_count": len(r.get("claims", [])),
            "pilot_count": len(r.get("pilot_items", [])),
            "error": r.get("error"),
        }
        for r in branch_results
    ],
    "claims": all_claims,
    "pilot_items": all_pilots,
}
log(
    f"Fan-out complete: {len(succeeded)}/{len(tasks)} succeeded, "
    f"{len(all_claims)} claims, {len(all_pilots)} pilot items."
)
print(json.dumps(summary, indent=2, ensure_ascii=False))
