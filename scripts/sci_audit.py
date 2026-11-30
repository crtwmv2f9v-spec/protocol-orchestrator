#!/usr/bin/env python3
"""Modular deterministic scientific deliverable auditor.

Pure Python 3.8+ standard library implementation with zero external
dependencies and zero hardcoded user paths.

Supported checks (--checks):
  - fingerprint    : Detect forbidden AI vendor/tool fingerprints in text/code/SVG/XML.
  - coreldraw-pdf  : Verify PDF BaseFont entries match provenance contract (upright Helvetica
                     for MATLAB PDFs detected via /Creator or /Producer; upright Arial otherwise).
  - coreldraw-svg  : Verify SVG XML has no NaN/inf/complex coords, italic/oblique,
                     forbidden elements, gradient strokes, or fill+fill-opacity conflicts.
  - zotero-cite    : Verify [[CiteKey]] tokens exist in Zotero/BBT library.json.
  - hygiene        : Detect stray macOS ._* sidecars, Office ~$* locks, forbidden project files.
  - all            : Automatically run all applicable checks by file type.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

SCRIPT_PATH = Path(__file__).resolve()
SCRIPTS_DIR = SCRIPT_PATH.parent

ALL_CHECKS = ("fingerprint", "coreldraw-pdf", "coreldraw-svg", "zotero-cite", "hygiene")
VALID_CHECK_TOKENS = set(ALL_CHECKS) | {"all"}

IGNORED_DIRS = frozenset({".git", "__pycache__"})
BINARY_EXTENSIONS = frozenset(
    {
        ".pdf",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".bmp",
        ".tif",
        ".tiff",
        ".webp",
        ".ico",
        ".zip",
        ".gz",
        ".tar",
        ".bz2",
        ".xz",
        ".7z",
        ".docx",
        ".xlsx",
        ".pptx",
        ".pyc",
        ".pyo",
        ".so",
        ".dylib",
        ".dll",
        ".exe",
        ".bin",
        ".h5",
        ".hdf5",
        ".npy",
        ".npz",
    }
)
CITE_EXTENSIONS = frozenset({".md", ".markdown", ".txt", ".rst", ".tex"})

# Dynamically constructed tokens so the auditor never embeds literal vendor strings.
_DOT_CFG_DIR = "." + "gem" + "ini"
_FORBIDDEN_AGENTS_DIR = "." + "agents"
_FORBIDDEN_ROOT_MD = "GEM" + "INI.md"

FINGERPRINT_PATTERNS: Tuple[Tuple[str, re.Pattern], ...] = (
    ("FP_TOOL_A", re.compile(r"\b" + "Anti" + "gravity" + r"\b", re.IGNORECASE)),
    ("FP_TOOL_C", re.compile(r"\b" + "Clau" + "de" + r"\b", re.IGNORECASE)),
    ("FP_TOOL_G", re.compile(r"\b" + "Gem" + "ini" + r"\b", re.IGNORECASE)),
    ("FP_TOOL_CG", re.compile(r"\b" + "Chat" + "GPT" + r"\b", re.IGNORECASE)),
    ("FP_TOOL_OA", re.compile(r"\b" + "Open" + "AI" + r"\b", re.IGNORECASE)),
    (
        "FP_CFG_PATH",
        re.compile(r"(?:~[/\\]|[/\\]|\b)" + re.escape(_DOT_CFG_DIR) + r"[/\\]", re.IGNORECASE),
    ),
    (
        "FP_GEN_BANNER",
        re.compile(r"\bGenerated\s+by\s+" + "AI" + r"\b", re.IGNORECASE),
    ),
)

ALLOWED_PDF_BASEFONTS = frozenset({"Arial", "ArialMT", "Arial-BoldMT", "Arial-Bold"})
ALLOWED_MATLAB_PDF_BASEFONTS = frozenset({"Helvetica", "Helvetica-Bold"})
RE_PDF_BASEFONT = re.compile(rb"/BaseFont\s*/([^\s/\[\]()<>]+)")
RE_PDF_TYPE3 = re.compile(rb"/Subtype\s*/Type3\b")
RE_PDF_SUBSET_PREFIX = re.compile(r"^[A-Z]{6}\+")
RE_PDF_STREAM = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.DOTALL)
RE_PDF_META_LIT = re.compile(rb"/(?:Creator|Producer)\s*\(([^)]{0,512})\)")
RE_PDF_META_HEX = re.compile(rb"/(?:Creator|Producer)\s*<([0-9A-Fa-f\s]{2,1024})>")
RE_PDF_MATLAB_PROVENANCE = re.compile(r"(?:\bmatlab\b|mathworks)", re.IGNORECASE)
RE_PDF_FORBIDDEN_ITALIC = re.compile(r"(?:italic|oblique|slant)", re.IGNORECASE)
RE_PDF_FORBIDDEN_FAMILY = re.compile(r"(?:^CM[A-Z0-9]|nimbus|helvetica)", re.IGNORECASE)

SVG_COORD_ATTRS = frozenset(
    {
        "d",
        "points",
        "x",
        "y",
        "x1",
        "y1",
        "x2",
        "y2",
        "cx",
        "cy",
        "r",
        "rx",
        "ry",
        "width",
        "height",
        "viewbox",
        "transform",
        "dx",
        "dy",
        "offset",
        "stroke-width",
        "font-size",
        "opacity",
        "fill-opacity",
        "stroke-opacity",
        "pathlength",
    }
)
SVG_FORBIDDEN_TAGS = frozenset(
    {"marker", "clippath", "mask", "filter", "use", "symbol", "image", "pattern", "style", "foreignobject"}
)
SVG_FORBIDDEN_ATTRS = frozenset(
    {"clip-path", "mask", "filter", "marker-start", "marker-mid", "marker-end"}
)
RE_SVG_NAN_INF = re.compile(r"(?<![A-Za-z_])[+-]?(?:nan|inf|infinity)(?![A-Za-z_])", re.IGNORECASE)
RE_SVG_COMPLEX = re.compile(
    r"(?<![A-Za-z_])[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?j(?![A-Za-z_])"
)
RE_SVG_URL_REF = re.compile(r"url\s*\(\s*#([^)\s'\"]+)\s*\)", re.IGNORECASE)
RE_SVG_ITALIC_VAL = re.compile(r"\b(?:italic|oblique)\b", re.IGNORECASE)
RE_CSS_FONT_STYLE_ITALIC = re.compile(r"font-style\s*:\s*(?:italic|oblique)\b", re.IGNORECASE)
RE_CSS_STROKE_URL = re.compile(r"stroke\s*:\s*url\s*\(\s*#[^)]+\)", re.IGNORECASE)

RE_ZOTERO_CITE = re.compile(r"\[\[([^\[\]\n|]+)(?:\|[^\[\]\n]*)?\]\]")
RE_OFFICE_LOCK = re.compile(r"^~\$.*\.(?:docx?|xlsx?|pptx?)$", re.IGNORECASE)


def _add_finding(
    findings: List[Dict[str, Any]],
    check: str,
    code: str,
    severity: str,
    location: str,
    message: str,
) -> None:
    findings.append(
        {
            "id": f"SCI-{len(findings) + 1:03d}",
            "check": check,
            "code": code,
            "severity": severity,
            "location": location,
            "message": message,
        }
    )


def _parse_excludes(raw_excludes: Sequence[str]) -> List[str]:
    patterns: List[str] = []
    for entry in raw_excludes:
        for part in entry.split(","):
            token = part.strip()
            if token:
                patterns.append(token)
    return patterns


def _is_excluded(path: Path, root: Path, excludes: Sequence[str]) -> bool:
    if not excludes:
        return False
    try:
        rel = path.relative_to(root).as_posix()
    except ValueError:
        rel = path.as_posix()
    name = path.name
    full = path.as_posix()
    for pat in excludes:
        if fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(name, pat) or fnmatch.fnmatch(full, pat):
            return True
        if pat in rel or pat in name or pat in full:
            return True
    return False


def _iter_files(target: Path, excludes: Sequence[str]) -> List[Path]:
    if target.is_file():
        return [] if _is_excluded(target, target.parent, excludes) else [target]
    collected: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(target):
        cur = Path(dirpath)
        kept_dirs: List[str] = []
        for d in sorted(dirnames):
            if d in IGNORED_DIRS:
                continue
            d_path = cur / d
            if _is_excluded(d_path, target, excludes):
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fname in sorted(filenames):
            f_path = cur / fname
            if _is_excluded(f_path, target, excludes):
                continue
            collected.append(f_path)
    return collected


def _is_likely_text(path: Path) -> bool:
    if path.suffix.lower() in BINARY_EXTENSIONS:
        return False
    try:
        with path.open("rb") as fh:
            sample = fh.read(4096)
    except OSError:
        return False
    return b"\x00" not in sample


def _display_loc(path: Path, root: Path, line: Optional[int] = None) -> str:
    try:
        rel = path.relative_to(root).as_posix() if root.is_dir() else path.name
    except ValueError:
        rel = str(path)
    return f"{rel}:{line}" if line is not None else rel


def run_fingerprint_check(
    target: Path, files: Sequence[Path], findings: List[Dict[str, Any]]
) -> int:
    scanned = 0
    for fpath in files:
        if not _is_likely_text(fpath):
            continue
        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        scanned += 1
        for line_no, line in enumerate(text.splitlines(), start=1):
            for rule_id, pat in FINGERPRINT_PATTERNS:
                m = pat.search(line)
                if m:
                    _add_finding(
                        findings,
                        "fingerprint",
                        "AI_FINGERPRINT_DETECTED",
                        "CRITICAL",
                        _display_loc(fpath, target, line_no),
                        f"Forbidden tool fingerprint matched ({rule_id}: {m.group(0)!r}).",
                    )
    return scanned


def _decode_pdf_meta_bytes(raw_val: bytes) -> str:
    if raw_val.startswith(b"\xfe\xff"):
        return raw_val[2:].decode("utf-16-be", errors="replace")
    if raw_val.startswith(b"\xff\xfe"):
        return raw_val[2:].decode("utf-16-le", errors="replace")
    return raw_val.decode("latin-1", errors="replace")


def _extract_pdf_basefonts_and_provenance(raw_bytes: bytes) -> Tuple[List[str], bool, str]:
    chunks: List[bytes] = [raw_bytes]
    for sm in RE_PDF_STREAM.finditer(raw_bytes):
        payload = sm.group(1)
        if not payload:
            continue
        try:
            chunks.append(zlib.decompress(payload))
        except zlib.error:
            continue

    found_fonts: List[str] = []
    seen: Set[str] = set()
    has_type3 = False
    provenance = "arial"
    for blob in chunks:
        if RE_PDF_TYPE3.search(blob):
            has_type3 = True
        if provenance == "arial":
            for mm in RE_PDF_META_LIT.finditer(blob):
                if RE_PDF_MATLAB_PROVENANCE.search(_decode_pdf_meta_bytes(mm.group(1))):
                    provenance = "matlab"
                    break
        if provenance == "arial":
            for hm in RE_PDF_META_HEX.finditer(blob):
                hex_clean = re.sub(rb"\s+", b"", hm.group(1))
                if len(hex_clean) % 2 == 1:
                    hex_clean += b"0"
                try:
                    decoded = _decode_pdf_meta_bytes(bytes.fromhex(hex_clean.decode("ascii")))
                except ValueError:
                    continue
                if RE_PDF_MATLAB_PROVENANCE.search(decoded):
                    provenance = "matlab"
                    break
        for fm in RE_PDF_BASEFONT.finditer(blob):
            raw_name = fm.group(1).decode("latin-1", errors="replace")
            if raw_name not in seen:
                seen.add(raw_name)
                found_fonts.append(raw_name)
    return found_fonts, has_type3, provenance


def run_coreldraw_pdf_check(
    target: Path, files: Sequence[Path], findings: List[Dict[str, Any]], explicit: bool
) -> int:
    scanned = 0
    for fpath in files:
        if fpath.suffix.lower() != ".pdf" and not (explicit and target.is_file()):
            continue
        try:
            raw = fpath.read_bytes()
        except OSError as exc:
            _add_finding(
                findings,
                "coreldraw-pdf",
                "PDF_READ_ERROR",
                "CRITICAL",
                _display_loc(fpath, target),
                f"Unable to read PDF: {exc}",
            )
            continue
        scanned += 1
        fonts, has_type3, provenance = _extract_pdf_basefonts_and_provenance(raw)
        is_matlab = provenance == "matlab"
        if has_type3:
            _add_finding(
                findings,
                "coreldraw-pdf",
                "PDF_TYPE3_FONT",
                "CRITICAL",
                _display_loc(fpath, target),
                (
                    "PDF embeds Type3 bitmap/path font (/Subtype /Type3); expected upright Helvetica for MATLAB PDF."
                    if is_matlab
                    else "PDF embeds Type3 bitmap/path font (/Subtype /Type3); set TrueType fonttype=42 with Arial."
                ),
            )
        allowed = ALLOWED_MATLAB_PDF_BASEFONTS if is_matlab else ALLOWED_PDF_BASEFONTS
        for raw_font in fonts:
            norm_font = RE_PDF_SUBSET_PREFIX.sub("", raw_font)
            if norm_font in allowed:
                continue
            if RE_PDF_FORBIDDEN_ITALIC.search(norm_font):
                _add_finding(
                    findings,
                    "coreldraw-pdf",
                    "PDF_FORBIDDEN_ITALIC_FONT",
                    "CRITICAL",
                    _display_loc(fpath, target),
                    f"Forbidden italic/oblique BaseFont '{raw_font}' (normalized '{norm_font}').",
                )
            elif is_matlab:
                _add_finding(
                    findings,
                    "coreldraw-pdf",
                    "PDF_NON_HELVETICA_FONT",
                    "CRITICAL",
                    _display_loc(fpath, target),
                    f"Non-Helvetica BaseFont '{raw_font}' in MATLAB PDF (normalized '{norm_font}'); allowed: Helvetica, Helvetica-Bold.",
                )
            elif RE_PDF_FORBIDDEN_FAMILY.search(norm_font):
                _add_finding(
                    findings,
                    "coreldraw-pdf",
                    "PDF_FORBIDDEN_FONT",
                    "CRITICAL",
                    _display_loc(fpath, target),
                    f"Forbidden TeX/Nimbus/Helvetica BaseFont '{raw_font}' (normalized '{norm_font}'); use Arial/ArialMT/Arial-BoldMT.",
                )
            else:
                _add_finding(
                    findings,
                    "coreldraw-pdf",
                    "PDF_NON_ARIAL_FONT",
                    "CRITICAL",
                    _display_loc(fpath, target),
                    f"Non-Arial BaseFont '{raw_font}' (normalized '{norm_font}'); allowed: Arial, ArialMT, Arial-BoldMT.",
                )
    return scanned


def _local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _parse_inline_style(style_str: str) -> Dict[str, str]:
    props: Dict[str, str] = {}
    for decl in style_str.split(";"):
        if ":" not in decl:
            continue
        k, v = decl.split(":", 1)
        key = k.strip().lower()
        val = v.strip()
        if key:
            props[key] = val
    return props


def run_coreldraw_svg_check(
    target: Path, files: Sequence[Path], findings: List[Dict[str, Any]], explicit: bool
) -> int:
    scanned = 0
    for fpath in files:
        if fpath.suffix.lower() != ".svg" and not (explicit and target.is_file()):
            continue
        scanned += 1
        loc = _display_loc(fpath, target)
        try:
            text = fpath.read_text(encoding="utf-8")
            root = ET.fromstring(text)
        except (OSError, ET.ParseError) as exc:
            _add_finding(
                findings,
                "coreldraw-svg",
                "SVG_PARSE_ERROR",
                "CRITICAL",
                loc,
                f"Failed to parse SVG XML: {exc}",
            )
            continue

        for elem in root.iter():
            tag_raw = _local_tag(elem.tag)
            tag_low = tag_raw.lower()

            # 1. Forbidden elements
            if tag_low in SVG_FORBIDDEN_TAGS:
                _add_finding(
                    findings,
                    "coreldraw-svg",
                    "SVG_FORBIDDEN_ELEMENT",
                    "CRITICAL",
                    loc,
                    f"Forbidden SVG element <{tag_raw}> breaks CorelDRAW vector import.",
                )

            # 2. <style> CSS block checks
            if tag_low == "style" and elem.text:
                if RE_CSS_FONT_STYLE_ITALIC.search(elem.text):
                    _add_finding(
                        findings,
                        "coreldraw-svg",
                        "SVG_FORBIDDEN_FONT_STYLE",
                        "CRITICAL",
                        loc,
                        "Forbidden italic/oblique font-style found inside SVG <style> block.",
                    )
                if RE_CSS_STROKE_URL.search(elem.text):
                    _add_finding(
                        findings,
                        "coreldraw-svg",
                        "SVG_GRADIENT_STROKE",
                        "CRITICAL",
                        loc,
                        "Forbidden gradient/url(#...) stroke found inside SVG <style> block.",
                    )

            # Normalize attributes and inline style
            attrs_low = {_local_tag(k).lower(): v for k, v in elem.attrib.items()}
            style_props = _parse_inline_style(attrs_low.get("style", ""))

            # 2b. Forbidden CorelDRAW attributes/styles (clip-path, mask, filter, marker-*)
            for fa in SVG_FORBIDDEN_ATTRS:
                attr_v = attrs_low.get(fa, "").strip()
                css_v = style_props.get(fa, "").strip()
                if (attr_v and attr_v.lower() != "none") or (css_v and css_v.lower() != "none"):
                    _add_finding(
                        findings,
                        "coreldraw-svg",
                        "SVG_FORBIDDEN_ATTRIBUTE",
                        "CRITICAL",
                        loc,
                        f"Forbidden CorelDRAW attribute/style '{fa}' on <{tag_raw}>.",
                    )

            # 3. Coordinate tokens: NaN / inf / complex (j)
            for attr_name, attr_val in attrs_low.items():
                if attr_name not in SVG_COORD_ATTRS:
                    continue
                m_bad = RE_SVG_NAN_INF.search(attr_val) or RE_SVG_COMPLEX.search(attr_val)
                if m_bad:
                    _add_finding(
                        findings,
                        "coreldraw-svg",
                        "SVG_INVALID_COORDINATE",
                        "CRITICAL",
                        loc,
                        f"Invalid numeric token {m_bad.group(0)!r} in <{tag_raw} {attr_name}=...>.",
                    )

            # 4. Italic / oblique font-style
            font_style_val = style_props.get("font-style", attrs_low.get("font-style", ""))
            if font_style_val and RE_SVG_ITALIC_VAL.search(font_style_val):
                _add_finding(
                    findings,
                    "coreldraw-svg",
                    "SVG_FORBIDDEN_FONT_STYLE",
                    "CRITICAL",
                    loc,
                    f"Forbidden font-style '{font_style_val}' on <{tag_raw}>.",
                )

            # 5. Gradient stroke
            stroke_val = style_props.get("stroke", attrs_low.get("stroke", ""))
            if stroke_val and RE_SVG_URL_REF.search(stroke_val):
                _add_finding(
                    findings,
                    "coreldraw-svg",
                    "SVG_GRADIENT_STROKE",
                    "CRITICAL",
                    loc,
                    f"Forbidden gradient/url stroke '{stroke_val}' on <{tag_raw}>.",
                )

            # 6. Combined fill="url(#...)" + fill-opacity conflict
            fill_val = style_props.get("fill", attrs_low.get("fill", ""))
            has_fill_opacity = ("fill-opacity" in attrs_low and attrs_low["fill-opacity"].strip() != "") or (
                "fill-opacity" in style_props and style_props["fill-opacity"].strip() != ""
            )
            if fill_val and RE_SVG_URL_REF.search(fill_val) and has_fill_opacity:
                _add_finding(
                    findings,
                    "coreldraw-svg",
                    "SVG_GRADIENT_FILL_OPACITY_CONFLICT",
                    "CRITICAL",
                    loc,
                    f"Element <{tag_raw}> combines fill='{fill_val}' with fill-opacity, causing CorelDRAW artifacts.",
                )

    return scanned


def _load_zotero_keys(lib_path: Path) -> Set[str]:
    data = json.loads(lib_path.read_text(encoding="utf-8"))
    keys: Set[str] = set()

    def _collect_item(item: Any) -> None:
        if isinstance(item, str) and item.strip():
            keys.add(item.strip())
        elif isinstance(item, dict):
            for field in ("citation-key", "citationKey", "citekey", "id", "key"):
                val = item.get(field)
                if isinstance(val, str) and val.strip():
                    keys.add(val.strip())

    if isinstance(data, list):
        for entry in data:
            _collect_item(entry)
    elif isinstance(data, dict):
        if isinstance(data.get("items"), list):
            for entry in data["items"]:
                _collect_item(entry)
        else:
            for k, v in data.items():
                if isinstance(k, str) and k.strip():
                    keys.add(k.strip())
                _collect_item(v)
    return keys


def run_zotero_cite_check(
    target: Path,
    files: Sequence[Path],
    zotero_lib: Path,
    strict_zotero: bool,
    findings: List[Dict[str, Any]],
    skipped_checks: Dict[str, str],
    explicit: bool,
) -> int:
    cite_files = [
        f
        for f in files
        if f.suffix.lower() in CITE_EXTENSIONS or (explicit and target.is_file() and _is_likely_text(f))
    ]
    if not zotero_lib.is_file():
        if strict_zotero:
            _add_finding(
                findings,
                "zotero-cite",
                "ZOTERO_LIB_MISSING",
                "CRITICAL",
                str(zotero_lib),
                f"Zotero library JSON not found (--strict-zotero enabled): {zotero_lib}",
            )
        else:
            skipped_checks["zotero-cite"] = f"SKIPPED: Zotero library not found at {zotero_lib}"
            _add_finding(
                findings,
                "zotero-cite",
                "ZOTERO_LIB_SKIPPED",
                "INFO",
                str(zotero_lib),
                f"SKIPPED zotero-cite check because library file was not found at {zotero_lib}.",
            )
        return 0

    try:
        valid_keys = _load_zotero_keys(zotero_lib)
    except (OSError, json.JSONDecodeError) as exc:
        _add_finding(
            findings,
            "zotero-cite",
            "ZOTERO_LIB_INVALID",
            "CRITICAL",
            str(zotero_lib),
            f"Failed to parse Zotero library JSON: {exc}",
        )
        return 0

    scanned = 0
    for fpath in cite_files:
        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        scanned += 1
        for line_no, line in enumerate(text.splitlines(), start=1):
            for cm in RE_ZOTERO_CITE.finditer(line):
                citekey = cm.group(1).strip()
                if not citekey:
                    continue
                if citekey not in valid_keys:
                    _add_finding(
                        findings,
                        "zotero-cite",
                        "ZOTERO_CITEKEY_MISSING",
                        "CRITICAL",
                        _display_loc(fpath, target, line_no),
                        f"Citation key '[[{citekey}]]' was not found in {zotero_lib.name}.",
                    )
    return scanned


def run_hygiene_check(
    target: Path, excludes: Sequence[str], findings: List[Dict[str, Any]]
) -> int:
    scanned = 0

    def _inspect_filename(fpath: Path, root: Path) -> None:
        name = fpath.name
        loc = _display_loc(fpath, root)
        if name.startswith("._"):
            _add_finding(
                findings,
                "hygiene",
                "HYGIENE_MACOS_SIDECAR",
                "CRITICAL",
                loc,
                f"Stray macOS AppleDouble/exFAT sidecar file detected: {name}",
            )
        elif RE_OFFICE_LOCK.match(name):
            _add_finding(
                findings,
                "hygiene",
                "HYGIENE_OFFICE_LOCKFILE",
                "CRITICAL",
                loc,
                f"Stray Office/Word temporary lock file detected: {name}",
            )
        elif name == _FORBIDDEN_ROOT_MD:
            _add_finding(
                findings,
                "hygiene",
                "HYGIENE_FORBIDDEN_AGENT_DOC",
                "CRITICAL",
                loc,
                f"Forbidden agent instruction file '{_FORBIDDEN_ROOT_MD}' found inside project workspace.",
            )

    if target.is_file():
        if not _is_excluded(target, target.parent, excludes):
            scanned = 1
            if _FORBIDDEN_AGENTS_DIR in target.parts:
                _add_finding(
                    findings,
                    "hygiene",
                    "HYGIENE_FORBIDDEN_AGENTS_DIR",
                    "CRITICAL",
                    target.as_posix(),
                    f"File resides inside forbidden '{_FORBIDDEN_AGENTS_DIR}/' directory.",
                )
            _inspect_filename(target, target.parent)
        return scanned

    for dirpath, dirnames, filenames in os.walk(target):
        cur = Path(dirpath)
        kept_dirs: List[str] = []
        for d in sorted(dirnames):
            if d in IGNORED_DIRS:
                continue
            d_path = cur / d
            if _is_excluded(d_path, target, excludes):
                continue
            if d == _FORBIDDEN_AGENTS_DIR:
                _add_finding(
                    findings,
                    "hygiene",
                    "HYGIENE_FORBIDDEN_AGENTS_DIR",
                    "CRITICAL",
                    _display_loc(d_path, target) + "/",
                    f"Forbidden '{_FORBIDDEN_AGENTS_DIR}/' directory found inside project workspace.",
                )
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            f_path = cur / fname
            if _is_excluded(f_path, target, excludes):
                continue
            scanned += 1
            _inspect_filename(f_path, target)

    return scanned


def _resolve_checks(checks_arg: str, target: Path) -> Tuple[List[str], List[str]]:
    tokens = [t.strip().lower() for t in checks_arg.split(",") if t.strip()]
    if not tokens:
        return [], ["empty --checks argument"]
    invalid = [t for t in tokens if t not in VALID_CHECK_TOKENS]
    if invalid:
        return [], invalid

    if "all" in tokens:
        if target.is_file():
            ext = target.suffix.lower()
            auto: List[str] = ["hygiene"]
            if ext == ".pdf":
                auto.append("coreldraw-pdf")
            elif ext == ".svg":
                auto.extend(["coreldraw-svg", "fingerprint"])
            else:
                if _is_likely_text(target):
                    auto.append("fingerprint")
                if ext in CITE_EXTENSIONS:
                    auto.append("zotero-cite")
            return auto, []
        return list(ALL_CHECKS), []

    ordered: List[str] = []
    for t in tokens:
        if t not in ordered:
            ordered.append(t)
    return ordered, []


def run_audit(
    target: Path,
    checks_arg: str,
    zotero_lib: Path,
    strict_zotero: bool = False,
    excludes: Sequence[str] = (),
) -> Tuple[int, Dict[str, Any]]:
    if not target.exists():
        return 2, {
            "passed": False,
            "critical_count": 1,
            "minor_count": 0,
            "checks_run": [],
            "findings": [
                {
                    "id": "SCI-001",
                    "check": "cli",
                    "code": "TARGET_NOT_FOUND",
                    "severity": "CRITICAL",
                    "location": str(target),
                    "message": f"Target path does not exist: {target}",
                }
            ],
        }

    checks_to_run, invalid_checks = _resolve_checks(checks_arg, target)
    if invalid_checks:
        return 2, {
            "passed": False,
            "critical_count": 1,
            "minor_count": 0,
            "checks_run": [],
            "findings": [
                {
                    "id": "SCI-001",
                    "check": "cli",
                    "code": "INVALID_CHECK_NAME",
                    "severity": "CRITICAL",
                    "location": "cli",
                    "message": "Unknown check token(s): "
                    + ", ".join(invalid_checks)
                    + f". Allowed: {', '.join(sorted(VALID_CHECK_TOKENS))}",
                }
            ],
        }

    exclude_patterns = _parse_excludes(excludes)
    files = _iter_files(target, exclude_patterns)
    findings: List[Dict[str, Any]] = []
    skipped_checks: Dict[str, str] = {}
    scanned_counts: Dict[str, int] = {}
    explicit_mode = "all" not in [t.strip().lower() for t in checks_arg.split(",")]

    for check in checks_to_run:
        if check == "fingerprint":
            scanned_counts[check] = run_fingerprint_check(target, files, findings)
        elif check == "coreldraw-pdf":
            scanned_counts[check] = run_coreldraw_pdf_check(target, files, findings, explicit_mode)
        elif check == "coreldraw-svg":
            scanned_counts[check] = run_coreldraw_svg_check(target, files, findings, explicit_mode)
        elif check == "zotero-cite":
            scanned_counts[check] = run_zotero_cite_check(
                target,
                files,
                zotero_lib,
                strict_zotero,
                findings,
                skipped_checks,
                explicit_mode,
            )
        elif check == "hygiene":
            scanned_counts[check] = run_hygiene_check(target, exclude_patterns, findings)

    critical_count = sum(1 for f in findings if f["severity"] == "CRITICAL")
    minor_count = sum(1 for f in findings if f["severity"] == "MINOR")
    passed = critical_count == 0
    payload: Dict[str, Any] = {
        "target": str(target.resolve()),
        "passed": passed,
        "critical_count": critical_count,
        "minor_count": minor_count,
        "checks_run": checks_to_run,
        "skipped_checks": skipped_checks,
        "files_scanned": scanned_counts,
        "findings": findings,
    }
    return (0 if passed else 2), payload


def build_parser() -> argparse.ArgumentParser:
    default_zotero = str(Path.home() / "CiteLibrary" / "library.json")
    parser = argparse.ArgumentParser(
        prog="sci_audit.py",
        description="Deterministic scientific deliverable auditor (fingerprint, CorelDRAW PDF/SVG, Zotero CiteKey, workspace hygiene).",
    )
    parser.add_argument("--target", required=True, help="Target file or directory to audit.")
    parser.add_argument(
        "--checks",
        default="all",
        help="Comma-separated check list: fingerprint,coreldraw-pdf,coreldraw-svg,zotero-cite,hygiene,all (default: all).",
    )
    parser.add_argument(
        "--zotero-lib",
        default=default_zotero,
        help=f"Path to Zotero/BBT library.json (default: {default_zotero}).",
    )
    parser.add_argument(
        "--strict-zotero",
        action="store_true",
        help="Emit CRITICAL instead of SKIPPED when --zotero-lib is missing.",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Glob or substring pattern to exclude (repeatable or comma-separated).",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output (default).")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    ns = parser.parse_args(argv)
    rc, payload = run_audit(
        target=Path(ns.target).expanduser(),
        checks_arg=ns.checks,
        zotero_lib=Path(ns.zotero_lib).expanduser(),
        strict_zotero=bool(ns.strict_zotero),
        excludes=ns.exclude,
    )
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return rc


if __name__ == "__main__":
    sys.exit(main())
