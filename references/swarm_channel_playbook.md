# Stage 4 Native Swarm Channel Playbook (Track B2)

**Scope:** Authoritative anti-contamination operating manual for Stage 4 Track B2 execution using the **untouched built-in Antigravity `swarm` tool** (`swarm`, `post_message`, `read_board`, `swarm_wait`).  
**Prerequisite:** `02_boundary_contract.md` is SHA-256 locked (`gate_guard.py verify-lock` exits `0`) AND `03_protocol_blueprint.md` explicitly selected **Track B2 — Native Swarm** with disjoint module ownership.

---

## 1. Non-Negotiable Anti-Contamination Redlines

1. **Cold-Start Workers ONLY — `fork` Is STRICTLY BANNED:**
   - NEVER pass `fork:"coordinator"` or `fork:"<member>"` to `swarm{action:"add", ...}`.
   - Rationale: Inheriting the coordinator's Stage 1–3 debate history re-introduces anchoring bias and context bloat (Boundary Redline AR-2). Every Stage 4 worker starts cold and reads ONLY the frozen files named in its brief (`02_boundary_contract.md`, `03_protocol_blueprint.md`, and its own scoped source paths).
2. **Hard Isolation of Stage 5 Judge — NEVER Inside the Swarm:**
   - The Stage 5 Cold-Start VETO Judge (`/proto-judge`, `scripts/wf_stage5_judge.py`) MUST **NEVER** be added to the Stage 4 swarm, MUST **NEVER** read the Stage 4 swarm board (`read_board`), and MUST **NEVER** share conversation history with any Stage 4 author or coordinator.
   - Stage 5 begins **only after** the Stage 4 swarm finishes, all temporary workers are closed, `04_candidate_protocol.md` + `04_evidence_manifest.md` are assembled, and `gate_guard.py audit-stage --stage 4 --json` passes.
3. **Strictly Disjoint File Ownership:**
   - Assign every authoring worker an exclusive output file (e.g., `<run_dir>/drafts/04a_lit_evidence.md`). Two workers editing the same file is a design defect.
   - Use `workspace:"share"` **only** when multiple authors edit or build inside the same git repository concurrently (and land/merge work before `kill`, because `kill` permanently deletes a `share`/`branch` workspace). Keep read-only verifiers (`cross-checker`) and disjoint-file writers on `workspace:"inherit"`.
4. **Model Discipline:**
   - Leave `model` unset on `swarm{action:"add"}` so every worker inherits the user's selected model unless the user explicitly asks otherwise.
   - If a worker hits quota or capacity limits, switch it in place with `swarm{action:"model", name:"...", model:"..."}` while it is `waiting`; NEVER `kill` and re-`add` for quota recovery.

---

## 2. Channel Isolation Topology (`#lit`, `#sop`, `#controls`, `#stats`, Quiet `main`)

Splitting Stage 4 work into topic channels prevents cross-domain chatter from waking unrelated workers or inflating every agent's context window.

### Standard Scientific Protocol Channels

| Channel | Worker Role(s) | Exclusive Output Artifact | Purpose |
| :--- | :--- | :--- | :--- |
| `main` *(quiet)* | Coordinator + all members (implicit) | Assembly into `04_candidate_protocol.md` & `04_evidence_manifest.md` | **LOW-VOLUME ONLY:** frozen contract SHA-256, cross-area interface changes, blockers, and final `[done]` handoffs. Never post drafting chatter here. |
| `#lit` | `lit-verifier` | `<run_dir>/drafts/04a_lit_evidence.md` | Verify every Stage 3 `[LITERATURE-NEEDED]` tag against primary DOIs / Zotero / labnotes; emit `EV-xxx` rows or downgrade unverified items to `[PILOT-NEEDED: <range>]`. |
| `#sop` | `sop-author` | `<run_dir>/drafts/04b_bench_sop.md` | Draft executable bench steps, reagent prep, instrument parameters, timing, and 1-page printable bench checklist using strict `[VERIFIED: EV-xxx]` / `[PILOT-NEEDED: <range>]` tags. |
| `#controls` | `controls-author` | `<run_dir>/drafts/04c_controls_fmea.md` | Draft positive/negative/vehicle/blank/drift controls, Pilot Go/No-Go gate tables, abort signals, and 1:1 mitigation mapping to `01_risk_ledger.md`. |
| `#stats` | `stats-author` | `<run_dir>/drafts/04d_stats_qc.md` | Draft power calculation, sample randomization/blinding schedule, pre-registered outlier/exclusion rules, and quantitative QC checks. |

### Exact Channel Commands (When Runtime `swarm` Supports `action:"channel"`)

1. **Name the swarm** and create only the channels needed for the active modules (never create a channel per trivial task):
   ```text
   swarm{action:"title", title:"stage-4 protocol drafting"}
   swarm{action:"channel", op:"create", channel:"lit", topic:"Literature verification and EV-ID manifest"}
   swarm{action:"channel", op:"create", channel:"sop", topic:"Bench SOP and instrumentation parameters"}
   swarm{action:"channel", op:"create", channel:"controls", topic:"Controls, anti-artifact redlines, and Pilot Go/No-Go gates"}
   swarm{action:"channel", op:"create", channel:"stats", topic:"Power analysis, blinding, and QC pipeline"}
   ```
2. **Spawn cold-start authors into their channel** (NO `fork`, NO `model` override):
   ```text
   swarm{action:"add", name:"lit-verifier", channels:["lit"],
         brief:"Cold-start worker. Read ONLY <run_dir>/02_boundary_contract.md and <run_dir>/03_protocol_blueprint.md. You exclusively own <run_dir>/drafts/04a_lit_evidence.md. Resolve every [LITERATURE-NEEDED] tag to [VERIFIED: EV-xxx] with verifiable locator or downgrade to [PILOT-NEEDED: <range>]. When complete, post '@cross-checker [done] <concise file + EV-ID summary>'."}
   ```
3. **Post area work inside the area channel** (`post_message{channel:"sop", text:"..."}`). For cross-area questions, address the specific channel (`@#lit is EV-004 dose verified?`) instead of `@all` (never use `@#main`).
4. **Archive completed channels** once verified (`swarm{action:"channel", op:"archive", channel:"lit"}`).

### Single-Board Fallback (When `action:"channel"` Is Not Exposed)

If the current runtime's `swarm` tool does not expose `action:"channel"`, enforce logical isolation on the single board:
- Prefix posts with area tags (`[#lit]`, `[#sop]`, `[#controls]`, `[#stats]`).
- Keep posts ultra-short (results and defects only; zero greetings, zero acknowledgments).
- Use strictly targeted `@name` peer handoffs (`@cross-checker`, `@sop-author`) so waiting workers are never woken unnecessarily.

---

## 3. Read-Only `cross-checker` (1:2–4 Verifier Ratio)

Always pair every **2 to 4 authoring workers** with **1 strictly read-only `cross-checker`** (`workspace:"inherit"`).

- **Read-Only Mandate:** `cross-checker` NEVER creates, edits, or deletes any protocol draft file. A verifier that edits files creates write-collisions and erodes audit independence.
- **Verification Scope:**
  1. Confirm `gate_guard.py verify-lock --run-dir <run_dir>` exits `0`.
  2. Verify zero `[LITERATURE-NEEDED]` tags remain across all draft files.
  3. Verify every `[VERIFIED: EV-xxx]` tag in `#sop`, `#controls`, and `#stats` drafts resolves cleanly to an `EV-xxx` entry with a verifiable locator in `#lit`'s draft.
  4. Verify zero `BLACKLIST:` forbidden terms from `02_boundary_contract.md` leaked into any draft.
  5. Check numeric/timing/sample-size consistency across `#sop`, `#controls`, and `#stats` (e.g., identical group counts `G1..Gn`, biological `n`, and Pilot Gate IDs `PG-*`).
  6. Run `sci_audit.py` on generated figures/scripts/manifests when applicable.
- **Peer-to-Peer Defect Loop:** When `cross-checker` finds a defect, it posts exact `file:line` + conflict + minimal fix directly to the owning `@author` (e.g., `@sop-author ...`) — **do NOT CC `@coordinator`** on intermediate rework cycles. Only once all defects are resolved does `cross-checker` post `@coordinator [done]` citing verified `#seq` posts.

### Optional Built-In Swarm Support Roles

- If `swarm_monitor` is present in available skills, spawn `monitor` on swarm startup per built-in `swarm` conventions (never assign tasks to or reply to `monitor`; silence it with a standalone `[done] <summary>` when finished).
- If `swarm_narrator` is present in available skills, spawn `narrator` per built-in `swarm` conventions (never brief it or assign protocol work).

---

## 4. Board Discipline: `#seq` Citations, `@name` Doorbells, and `[done]` Handoffs

- **`#seq` Citations Mandatory:** Refer to earlier reports by board sequence number (`@cross-checker verify #7 and #9`, `@sop-author align EV-IDs with #6`). **Never copy-paste or paraphrase** another worker's multi-paragraph output onto the board.
- **`@name` Is a Wakeup Doorbell, Never a CC:** Every `@mention` wakes that agent and spends a turn. Tag ONLY the next actor in the pipeline (`author -> @cross-checker`, `cross-checker -> @author`, `cross-checker -> @coordinator [done]`). Reserve `@all` strictly for swarm-wide rule changes or frozen interface updates.
- **`[done]` Prefix Convention:** Every final deliverable handoff MUST begin with `[done]` immediately after the `@mention`:
  - Worker to verifier: `@cross-checker [done] drafts/04b_bench_sop.md ready; 12 [VERIFIED: EV-xxx] tags, 2 [PILOT-NEEDED] gates.`
  - Verifier to coordinator: `@coordinator [done] Verified #6, #8, #10, #11; 0 unresolved [LITERATURE-NEEDED], 0 blacklist leaks, cross-module n/group parity confirmed.`
- **Free Sleeping (`swarm_wait`):** Workers and coordinators MUST use `swarm_wait{since:<highest_read_seq>}` rather than polling `read_board` in a loop. Always pass the highest sequence number actually read (never the unread board head).

---

## 5. Swarm Teardown Barrier & Handoff to Stage 5 (`/proto-judge`)

Execute these exact steps in order to maintain strict Stage 4 -> Stage 5 air-gapping:

1. **Assemble Final Stage 4 Artifacts:** Coordinator merges the verified disjoint drafts into `<run_dir>/04_candidate_protocol.md` and `<run_dir>/04_evidence_manifest.md`.
2. **Run Deterministic Gate 4 Audit:**
   ```bash
   python3 scripts/gate_guard.py audit-stage --run-dir <run_dir> --stage 4 --json
   ```
   Confirm exit code `0` (`critical_count == 0`). If applicable, also run `scripts/sci_audit.py`.
3. **Close the Swarm Cleanly:**
   - Land/save all outputs first, then `swarm{action:"kill", name:"..."}` temporary authors and `cross-checker` (leave `monitor`/`narrator` untouched unless user asks to kill them).
   - Post one unaddressed final line `[done] Stage 4 assembly verified; swarm closed.` so `monitor` goes quiet.
4. **Human Checkpoint (Recommended):** Advise the user to run `/compact` in their chat UI before invoking Stage 5 (`/proto-judge`). *(Human action only — agents never execute UI slash commands.)*
5. **Launch Isolated Stage 5 VETO Judge:** Invoke `scripts/wf_stage5_judge.py` via `run_workflow` completely outside the swarm. The Judge starts cold, receives **only** the 4 allowlisted files (`02_boundary_contract.md`, `01_risk_ledger.md`, `04_candidate_protocol.md`, `04_evidence_manifest.md`) plus deterministic audit JSON, and emits `05_judge_verdict.json` + `05_judge_verdict.md`.
