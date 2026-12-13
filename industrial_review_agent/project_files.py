"""Project-file ingestion for the Industrial Review Agent (v2).

Reads real project files — JSON (Footing Design Pro schema), CSV load
tables / key-value sheets, plain-text / Markdown specs (English and
Arabic labels), and text-based PDFs — merges them into one footing
input, and reports, with provenance:

* extracted fields (value + source file + source line),
* missing required inputs (gaps),
* contradictions: the same field stated with different values in
  different files, and sanity conflicts inside the merged data.

No paid APIs, no network, no third-party packages. PDF text comes from
``pdftotext`` when available, otherwise from a small built-in extractor
for uncompressed/FlateDecode text streams. Scanned/image PDFs yield no
text and are reported as such — never guessed.
"""
from __future__ import annotations

import csv
import io
import json
import re
import shutil
import subprocess
import zlib
from dataclasses import dataclass, field
from pathlib import Path

LOAD_CASES = ("SEIS_L", "SEIS_R", "DL", "LR", "CL", "WL1", "WL2",
              "WR1", "WR2", "WE1", "WE2", "T1", "T2", "LL")
COMPONENTS = ("fx", "fy", "fz", "mx", "my", "mz")

# canonical field -> (aliases, unit note). Aliases matched case-insensitively
# in CSV keys and in "label = value" / "label: value" text lines.
FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "qaKpa": ("qa", "qaKpa", "allowable bearing", "bearing capacity",
              "soil bearing", "قدرة تحمل التربة", "إجهاد التربة المسموح",
              "تحمل التربة"),
    "fcMpa": ("fc", "f'c", "f’c", "fcMpa", "concrete strength",
              "مقاومة الخرسانة", "اجهاد الخرسانة", "إجهاد الخرسانة"),
    "fyMpa": ("fy", "fyMpa", "steel yield", "yield strength",
              "مقاومة الحديد", "إجهاد خضوع الحديد", "اجهاد الحديد"),
    "coverMm": ("cover", "coverMm", "concrete cover", "الغطاء الخرساني",
                "الكفر", "الغطاء"),
    "foundingDepthMm": ("founding depth", "foundingDepthMm",
                        "foundingDepth", "founding_depth",
                        "foundation depth", "عمق التأسيس", "عمق الاساس",
                        "عمق الأساس"),
    "frictionMu": ("friction", "frictionMu", "mu", "معامل الاحتكاك"),
    "gammaSoilKnM3": ("gamma soil", "soil unit weight", "gammaSoilKnM3",
                      "وزن التربة", "كثافة التربة"),
    "gammaConcreteKnM3": ("gamma concrete", "concrete unit weight",
                          "gammaConcreteKnM3", "وزن الخرسانة"),
    "bMm": ("bMm", "footing width", "width b", "عرض القاعدة"),
    "lMm": ("lMm", "footing length", "length l", "طول القاعدة"),
    "hMm": ("hMm", "footing thickness", "thickness h", "سماكة القاعدة",
            "سمك القاعدة"),
    "pedestalBMm": ("pedestalBMm", "pedestal width", "عرض الرقبة",
                    "عرض العمود"),
    "pedestalLMm": ("pedestalLMm", "pedestal length", "طول الرقبة",
                    "طول العمود"),
    # footing BOTTOM (mat) bar diameters — NOT pedestal bars
    "barDiaXMm": ("barDiaXMm", "bar dia x", "bottom bar dia x",
                  "footing bottom bar diameter x", "قطر حديد الفرشة اتجاه X",
                  "قطر الحديد"),
    "barDiaZMm": ("barDiaZMm", "bar dia z", "bottom bar dia z",
                  "footing bottom bar diameter z", "قطر حديد الفرشة اتجاه Z"),
    "lambdaConcrete": ("lambdaConcrete", "lambda concrete"),
    "pedestalOffsetXMm": ("pedestalOffsetXMm", "pedestal offset x"),
    "pedestalOffsetZMm": ("pedestalOffsetZMm", "pedestal offset z"),
    "requiredFsSliding": ("requiredFsSliding", "fs sliding",
                          "عامل أمان الانزلاق"),
    "requiredFsOverturning": ("requiredFsOverturning", "fs overturning",
                              "عامل أمان الانقلاب"),
}
# fields whose absence blocks a trustworthy verdict
REQUIRED_FIELDS = ("qaKpa", "fcMpa", "fyMpa", "coverMm",
                   "foundingDepthMm", "pedestalBMm", "pedestalLMm")
# numeric fields compared across files for contradictions
CONFLICT_FIELDS = tuple(FIELD_ALIASES) + ("mode",)


@dataclass
class Extracted:
    field: str
    value: object
    source: str
    line: str = ""


@dataclass
class ProjectData:
    raw: dict = field(default_factory=dict)
    extracted: list[Extracted] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)

    def add(self, fld: str, value, source: str, line: str = "") -> None:
        """Record a value; a different later value is a contradiction."""
        for prev in self.extracted:
            if prev.field == fld and not _same(prev.value, value):
                self.conflicts.append(
                    f"{fld}: {prev.value!r} ({prev.source}) vs "
                    f"{value!r} ({source}) — engineer must confirm which "
                    f"governs; first value kept, verdict cannot be PASS")
                self.extracted.append(Extracted(fld, value, source, line))
                return
        self.extracted.append(Extracted(fld, value, source, line))
        if fld.startswith("loads."):
            _, case, comp = fld.split(".")
            self.raw.setdefault("loads", {}).setdefault(case, {})[comp] = value
        elif fld not in self.raw:
            self.raw[fld] = value


def _same(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= max(1e-9, 0.001 * max(abs(a), abs(b)))
    return a == b


_NUM = r"[-+]?\d+(?:\.\d+)?"


def _to_float(s: str):
    try:
        return float(str(s).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- PDF text
def pdf_text(path: Path) -> tuple[str, str]:
    """Return (text, method). Empty text = scanned/encrypted, reported."""
    exe = shutil.which("pdftotext")
    if exe:
        try:
            out = subprocess.run([exe, "-layout", str(path), "-"],
                                 capture_output=True, timeout=60)
            text = out.stdout.decode("utf-8", "replace")
            if text.strip():
                return text, "pdftotext"
        except (OSError, subprocess.TimeoutExpired):
            pass
    return _pdf_text_builtin(path.read_bytes()), "builtin"


def _pdf_text_builtin(data: bytes) -> str:
    """Minimal extractor: FlateDecode streams, Tj/TJ/'/\" text operators."""
    chunks: list[str] = []
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
        blob = m.group(1)
        try:
            blob = zlib.decompress(blob)
        except zlib.error:
            pass
        for s in re.findall(rb"\((?:\\.|[^\\()])*\)\s*(?:Tj|'|\")", blob):
            chunks.append(_unescape_pdf(s[1:s.rfind(b")")]))
        for arr in re.findall(rb"\[(.*?)\]\s*TJ", blob, re.S):
            parts = [_unescape_pdf(p[1:-1])
                     for p in re.findall(rb"\((?:\\.|[^\\()])*\)", arr)]
            if parts:
                chunks.append("".join(parts))
    return "\n".join(c for c in chunks if c.strip())


def _unescape_pdf(b: bytes) -> str:
    b = (b.replace(rb"\(", b"(").replace(rb"\)", b")")
           .replace(rb"\\", b"\\").replace(rb"\n", b"\n"))
    return b.decode("utf-8", "replace")


# ---------------------------------------------------------------- parsers
def parse_json(text: str, source: str, data: ProjectData) -> None:
    obj = json.loads(text)
    if not isinstance(obj, dict):
        data.warnings.append(f"{source}: JSON root is not an object — skipped")
        return
    for key, value in obj.items():
        if key == "loads" and isinstance(value, dict):
            for case, comps in value.items():
                if isinstance(comps, dict):
                    for comp, v in comps.items():
                        if isinstance(v, (int, float)):
                            data.add(f"loads.{case}.{comp}", float(v), source)
            continue
        if key in CONFLICT_FIELDS or key in ("name", "mode", "pressureBasis",
                                             "allowPartialContact",
                                             "clConfirmedDeadType",
                                             "combinations", "schemaVersion",
                                             "codeBasis"):
            if key in CONFLICT_FIELDS:
                data.add(key, value, source)
            elif key not in data.raw:
                data.raw[key] = value
                data.extracted.append(Extracted(key, value, source))
        elif key not in data.raw:
            data.raw[key] = value


def parse_csv(text: str, source: str, data: ProjectData) -> None:
    rows = [r for r in csv.reader(io.StringIO(text)) if any(c.strip() for c in r)]
    if not rows:
        data.warnings.append(f"{source}: empty CSV")
        return
    header = [c.strip().lower() for c in rows[0]]
    if header and header[0] in ("case", "load case", "الحالة") and \
            any(h in COMPONENTS for h in header):
        for row in rows[1:]:
            case = row[0].strip().upper()
            if case not in LOAD_CASES:
                data.warnings.append(
                    f"{source}: unknown load case {case!r} — row skipped")
                continue
            for h, cell in zip(header[1:], row[1:]):
                if h in COMPONENTS and cell.strip() != "":
                    v = _to_float(cell)
                    if v is None:
                        data.warnings.append(
                            f"{source}: {case}.{h} not numeric: {cell!r}")
                    else:
                        data.add(f"loads.{case}.{h}", v, source,
                                 ",".join(row))
        return
    # key,value[,unit] sheet
    start = 1 if header and header[0] in ("key", "parameter", "field",
                                         "المعامل") else 0
    for row in rows[start:]:
        if len(row) < 2:
            continue
        key, cell = row[0].strip(), row[1].strip()
        fld = _field_for_label(key)
        if fld is None:
            if key.upper() in LOAD_CASES:  # DL,325.133  (vertical load)
                v = _to_float(cell)
                if v is not None:
                    data.add(f"loads.{key.upper()}.fy", v, source,
                             ",".join(row))
                continue
            data.warnings.append(f"{source}: unrecognised parameter {key!r}")
            continue
        v = _to_float(cell)
        if v is None:
            data.warnings.append(f"{source}: {key} not numeric: {cell!r}")
        else:
            data.add(fld, _convert_unit(fld, v, row[2] if len(row) > 2 else ""),
                     source, ",".join(row))


def _field_for_label(label: str):
    lab = label.strip().lower()
    for fld, aliases in FIELD_ALIASES.items():
        if lab in (a.lower() for a in aliases):
            return fld
    return None


def _convert_unit(fld: str, v: float, unit: str) -> float:
    """Metres -> mm for dimension fields when the unit says so, or when a
    dimension value is implausibly small for mm (< 20)."""
    u = unit.strip().lower()
    if fld in ("bMm","lMm","hMm","pedestalBMm","pedestalLMm","foundingDepthMm","coverMm") and (u in ("m", "meter", "metre", "متر")
                               or (not u and 0 < v < 20)):
        return v * 1000.0
    if fld == "qaKpa" and u in ("t/m2", "t/m²", "ton/m2"):
        return v * 9.80665
    return v


_LABEL_PATTERNS = []
for _fld, _aliases in FIELD_ALIASES.items():
    for _a in _aliases:
        # Label must be a whole token, not a substring of another word:
        # "discover 75 mm" must not extract coverMm=75 (owner review
        # 2026-12-12). The value must follow the label on the same line.
        _LABEL_PATTERNS.append((_fld, re.compile(
            r"(?<![A-Za-z0-9_])" + re.escape(_a) +
            r"(?![A-Za-z0-9_])\s*(?:=|:|is|هو)?\s*(" + _NUM + r")\s*"
            r"(kPa|MPa|mm|m\b|t/m2|kN/m3|متر|مم)?", re.I)))


def parse_text(text: str, source: str, data: ProjectData) -> None:
    if not text.strip():
        data.warnings.append(
            f"{source}: no extractable text (scanned/image PDF?) — "
            f"nothing extracted, OCR not attempted")
        return
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        # dimensions: footing 2600x2600x600 mm / قاعدة 2.6x2.6x0.6 m
        m = re.search(r"(?:footing|foundation|قاعدة|الأساس|الاساس)[^0-9]{0,20}"
                      r"(" + _NUM + r")\s*[x×]\s*(" + _NUM + r")"
                      r"(?:\s*[x×]\s*(" + _NUM + r"))?\s*(mm|m\b|مم|متر)?",
                      line, re.I)
        if m:
            unit = m.group(4) or ""
            for fld, g in zip(("bMm", "lMm", "hMm"), m.groups()[:3]):
                if g:
                    data.add(fld, _convert_unit(fld, float(g), unit),
                             source, line)
            continue
        m = re.search(r"(?:pedestal|column|رقبة|عمود)[^0-9]{0,20}"
                      r"(" + _NUM + r")\s*[x×]\s*(" + _NUM + r")"
                      r"\s*(mm|m\b|مم|متر)?", line, re.I)
        if m:
            unit = m.group(3) or ""
            data.add("pedestalBMm",
                     _convert_unit("pedestalBMm", float(m.group(1)), unit),
                     source, line)
            data.add("pedestalLMm",
                     _convert_unit("pedestalLMm", float(m.group(2)), unit),
                     source, line)
            continue
        # load line: DL Fy=325.133 Fx=0 Mz=120  /  DL: 325.133 kN
        m = re.match(r"[-*]?\s*(" + "|".join(LOAD_CASES) + r")\b(.*)",
                     line, re.I)
        if m:
            case, rest = m.group(1).upper(), m.group(2)
            comps = re.findall(r"\b(fx|fy|fz|mx|my|mz)\s*=\s*(" + _NUM + r")",
                               rest, re.I)
            if comps:
                for comp, v in comps:
                    data.add(f"loads.{case}.{comp.lower()}", float(v),
                             source, line)
            else:
                # Only "DL: 325" / "DL = 325" is a bare vertical load.
                # "LL qa=500" is NOT LL.fy=500 and NOT qaKpa=500: a
                # spec token on a load line counts for neither field
                # (owner review 2026-12-12).
                m2 = re.match(r"\s*[:=]\s*(" + _NUM + r")\s*(?:kN|كيلو)?\b",
                              rest)
                if m2:
                    data.add(f"loads.{case}.fy", float(m2.group(1)),
                             source, line)
            continue
        for key in ("clConfirmedDeadType", "allowPartialContact",
                    "settlementVerifiedByEngineer",
                    "groundwaterVerifiedByEngineer"):
            m = re.search(key + r"\s*[:=]\s*(true|false|yes|no)", line, re.I)
            if m and key not in data.raw:
                data.raw[key] = m.group(1).lower() in ("true", "yes")
                data.extracted.append(Extracted(key, data.raw[key], source, line))
        for key in ("settlementVerificationRef",
                    "groundwaterVerificationRef"):
            m = re.search(key + r"\s*[:=]\s*(.+)$", line, re.I)
            if m and key not in data.raw:
                data.raw[key] = m.group(1).strip()
                data.extracted.append(Extracted(key, data.raw[key], source, line))
        m = re.search(r"pressureBasis\s*[:=]\s*(GROSS|NET)", line, re.I)
        if m and "pressureBasis" not in data.raw:
            data.raw["pressureBasis"] = m.group(1).upper()
            data.extracted.append(Extracted("pressureBasis", data.raw["pressureBasis"], source, line))
        if re.search(r"\bAUTO\b", line) and "mode" not in data.raw:
            data.add("mode", "AUTO", source, line)
        elif re.search(r"\bMANUAL\b", line) and "mode" not in data.raw:
            data.add("mode", "MANUAL", source, line)
        for fld, pat in _LABEL_PATTERNS:
            m = pat.search(line)
            if m:
                data.add(fld, _convert_unit(fld, float(m.group(1)),
                                            m.group(2) or ""), source, line)
                break


PARSERS = {".json": "json", ".csv": "csv", ".txt": "text", ".md": "text",
           ".pdf": "pdf"}


def read_project_files(paths) -> ProjectData:
    """Merge project files into one footing input with full provenance."""
    data = ProjectData()
    for p in paths:
        path = Path(p)
        source = path.name
        data.sources.append(source)
        if not path.exists():
            data.warnings.append(f"{source}: file not found")
            continue
        kind = PARSERS.get(path.suffix.lower())
        if kind is None:
            data.warnings.append(
                f"{source}: unsupported type {path.suffix} "
                f"(supported: JSON, CSV, TXT, MD, PDF)")
            continue
        if kind == "pdf":
            text, method = pdf_text(path)
            before = len(data.extracted)
            parse_text(text, source, data)
            got = [e.field for e in data.extracted[before:]
                   if e.source == source]
            data.warnings.append(
                f"{source}: PDF text via {method}; the ENTIRE "
                f"extracted text is only {len(text)} chars"
                + (f", yielding just {', '.join(got)} — no further "
                   "detail (soil profile, groundwater, settlement) "
                   "exists in this source" if got else
                   ", yielding no fields — source detail is absent"))
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if kind == "json":
            try:
                parse_json(text, source, data)
            except json.JSONDecodeError as e:
                data.warnings.append(f"{source}: invalid JSON: {e}")
        elif kind == "csv":
            parse_csv(text, source, data)
        else:
            parse_text(text, source, data)
    _analyse(data)
    return data


def _analyse(data: ProjectData) -> None:
    raw = data.raw
    for fld in REQUIRED_FIELDS:
        if fld not in raw:
            data.gaps.append(f"{fld}: not found in any project file")
    loads = raw.get("loads") or {}
    if not loads:
        data.gaps.append("loads: no load cases found in any project file")
    elif "DL" not in loads:
        data.gaps.append("loads.DL: dead load case missing")
    for case, comps in loads.items():
        if "fy" not in comps:
            data.gaps.append(
                f"loads.{case}.fy: vertical component missing "
                f"(missing is not zero)")
    if raw.get("mode") == "MANUAL":
        for fld in ("bMm", "lMm", "hMm"):
            if fld not in raw:
                data.gaps.append(f"{fld}: MANUAL mode but dimension missing")
    # sanity contradictions inside the merged data
    def num(f):
        v = raw.get(f)
        return v if isinstance(v, (int, float)) else None
    qa, fc, fy = num("qaKpa"), num("fcMpa"), num("fyMpa")
    if qa is not None and not (20 <= qa <= 2000):
        data.conflicts.append(f"qaKpa={qa} kPa outside plausible range "
                              f"20–2000 — check units (t/m² vs kPa?)")
    if fc is not None and not (10 <= fc <= 100):
        data.conflicts.append(f"fcMpa={fc} MPa outside plausible range "
                              f"10–100 — check units")
    if fy is not None and not (200 <= fy <= 600):
        data.conflicts.append(f"fyMpa={fy} MPa outside plausible range "
                              f"200–600 — check units")
    b, l, h = num("bMm"), num("lMm"), num("hMm")
    pb, pl = num("pedestalBMm"), num("pedestalLMm")
    for fld, v in (("bMm", b), ("lMm", l), ("hMm", h),
                   ("pedestalBMm", pb), ("pedestalLMm", pl)):
        if v is not None and v <= 0:
            data.conflicts.append(f"{fld}={v} must be > 0")
    if b and pb and pb >= b:
        data.conflicts.append(f"pedestalBMm={pb} >= footing bMm={b}")
    if l and pl and pl >= l:
        data.conflicts.append(f"pedestalLMm={pl} >= footing lMm={l}")
    cover = num("coverMm")
    if h and cover and cover >= h / 2:
        data.conflicts.append(f"coverMm={cover} >= half thickness hMm={h}")
    if loads and all(abs(c.get("fy", 0)) == 0 for c in loads.values()
                     if "fy" in c) and any("fy" in c for c in loads.values()):
        data.conflicts.append("all vertical loads are zero — "
                              "load table probably incomplete")


def review(paths):
    """Full v2 review: ingest files, run engine, apply honesty rules.

    Returns (overall, result, data). A PASS is downgraded to
    NOT_VERIFIED when files contradict each other or required inputs
    are missing — the agent never invents PASS. Overall also stays
    NOT_VERIFIED while settlement/groundwater are not performed and
    no engineer-attested external verification (with reference) is
    supplied; result.computed_overall carries the computed verdict.
    """
    from .engine_port import design
    data = read_project_files(paths)
    result, engine_gaps = design(data.raw)
    # Input/output contradiction check (in addition to cross-file and
    # sanity checks): provided bottom-bar diameter must equal the
    # specified barDiaXMm/barDiaZMm when the files state them.
    for r in result.reinforcement:
        key = "barDiaXMm" if r["direction"] == "X" else "barDiaZMm"
        specified = data.raw.get(key)
        if isinstance(specified, (int, float)) and \
                abs(float(specified) - r["barDiaMm"]) > 1e-9:
            data.conflicts.append(
                f"{key}: specified Ø{float(specified):g} mm (input) vs "
                f"provided Ø{r['barDiaMm']:g} mm (output) — input/output "
                "contradiction; verdict cannot be PASS")
    overall = result.overall
    if overall == "PASS" and (data.conflicts or data.gaps):
        overall = "NOT_VERIFIED"
    data.gaps.extend(g for g in engine_gaps if g not in data.gaps)
    return overall, result, data
