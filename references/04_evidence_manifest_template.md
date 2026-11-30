# 04_evidence_manifest.md — Stage 4 Verifiable Evidence Manifest

**Status:** STAGE 4 DELIVERABLE (Audited by `gate_guard.py audit-stage --stage 4 --json` and Stage 5 Cold-Start VETO Judge)  
**Candidate Protocol:** `04_candidate_protocol.md`  
**Contract Reference:** `02_boundary_contract.md`

---

## 1. Evidence Integrity Rules

1. **Exact 1:1 ID Parity:** Every `[VERIFIED: EV-xxx]` tag appearing in `04_candidate_protocol.md` MUST have a matching row (`EV-xxx`) in the Evidence Table below. Missing IDs fail `gate_guard.py audit-stage --stage 4` as `CRITICAL`.
2. **Verifiable Locators Only:** Every row MUST supply a concrete, independently checkable locator:
   - Peer-reviewed publication: `DOI:10.xxxx/...` or `PMID:xxxxxxxx` (optionally paired with Zotero `[[CiteKey]]`, verifiable via `scripts/sci_audit.py --checks zotero-cite`).
   - Vendor datasheet / instrument manual: Manufacturer + Cat./Model # + Document Rev + Section/Page.
   - Local lab data or specification: Exact relative/repo path with line range (`path/to/file.md:L10-L25`) or LabNote ID (`LN-YYYYMMDD-xx`).
3. **Zero Fabricated Precision:** Unacceptable locators (`"standard practice"`, `"common knowledge"`, `"author memory"`, bare author-year without DOI/CiteKey, or guessed DOIs) are `CRITICAL` defects under Stage 5 Dimension D1 (`d1_hallucination`).
4. **Honest Downgrade Rule:** If a Stage 3 `[LITERATURE-NEEDED]` parameter cannot be backed by a verifiable locator during Stage 4, do **NOT** invent an `EV-ID`. Remove `[LITERATURE-NEEDED]` from `04_candidate_protocol.md`, replace it with `[PILOT-NEEDED: <bounded_range>]`, bind it to a Pilot Go/No-Go gate, and log the downgrade in Section 3 below.

---

## 2. Verifiable Evidence Table

| EV-ID | Claim/Parameter | Source Type | Verifiable Locator (DOI / File:Line / LabNote ID) | Scope & Caveats |
| :--- | :--- | :--- | :--- | :--- |
| EV-001 | `<Exact parameter value, threshold, or mechanistic claim cited via [VERIFIED: EV-001]>` | Peer-Reviewed Paper / Datasheet / Lab Note / Spec File | `<DOI:10.xxxx/xxxxx \| [[CiteKey]] \| path/to/file:L12-L34 \| LN-YYYYMMDD-01>` | `<Species/substrate/temperature scope, unit conversions, and known caveats>` |
| EV-002 | `<Second verified parameter or control specification cited via [VERIFIED: EV-002]>` | Manufacturer Datasheet / SOP | `<Vendor Cat# XXXXX, Rev Y.Z, Section 4.2 p. 11>` | `<Shelf-life, matrix compatibility, or instrument tolerance caveat>` |
| EV-003 | `<Third verified baseline, drift rate, or statistical assumption cited via [VERIFIED: EV-003]>` | Local Lab Note / Prior Run | `<LN-YYYYMMDD-02 (or local/data/summary.csv:L1-L40)>` | `<Exact prior run conditions and transferability limits>` |

---

## 3. Downgraded `[LITERATURE-NEEDED]` to `[PILOT-NEEDED]` Traceability Ledger

Record every Stage 3 `[LITERATURE-NEEDED]` item that could not be verified with an authoritative locator and was converted to `[PILOT-NEEDED: <range>]` in `04_candidate_protocol.md`.

| Pilot ID | Original Stage 3 Parameter | Assigned `[PILOT-NEEDED: <range>]` Tag | Bound Pilot Gate ID | Reason Not Literature-Verified |
| :--- | :--- | :--- | :--- | :--- |
| PILOT-001 | `<Parameter name from 03_protocol_blueprint.md>` | `[PILOT-NEEDED: 10-100 uM]` | `PG-1` | `<No primary literature match for this exact substrate/matrix>` |

---

## 4. Gate 4 Mechanical Pre-Flight Checklist

- [ ] Zero `[LITERATURE-NEEDED]` tags remain anywhere in `04_candidate_protocol.md`.
- [ ] Every `[VERIFIED: EV-xxx]` tag in `04_candidate_protocol.md` appears in Section 2 above with a real, verifiable locator.
- [ ] `python3 scripts/gate_guard.py audit-stage --run-dir <run_dir> --stage 4 --json` exits `0` (`critical_count == 0`).
- [ ] Optional (when Zotero `[[CiteKey]]` tokens are present): `python3 scripts/sci_audit.py --target <run_dir>/04_evidence_manifest.md --checks zotero-cite --json` exits `0`.
