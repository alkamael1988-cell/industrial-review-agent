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

# Resource limits for files arriving from third parties (contractors,
# steel suppliers). A file/stream over a limit is skipped or truncated
# AND recorded as a gap, so the verdict stays NOT_VERIFIED — a partial
# read must never look like a complete one.
MAX_INPUT_FILE_BYTES = 50 * 1024 * 1024      # any single project file
MAX_PDF_STREAM_BYTES = 20 * 1024 * 1024      # one decompressed stream
MAX_PDF_TOTAL_STREAM_BYTES = 50 * 1024 * 1024  # all streams in one PDF
MAX_EXTRACTED_TEXT_CHARS = 10 * 1024 * 1024  # text handed to the parser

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
# Optional fields whose JSON null is an explicit decision ("no load
# point / no override / no auto bound"), not a blank to be filled:
# null vs a stated value is a contradiction in either file order
# (review r3 #4). Every other field keeps r2 #7 blank-fill semantics.
OPTIONAL_NULL_FIELDS = ("loadPointMm", "effectiveDepthMm",
                        "autoMinMm", "autoMaxMm")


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
        """Record a value; a different later value is a contradiction.
        A blank/null value is recorded as MISSING (review r2 #7): it
        never erases a known value, and a later real value fills it —
        but while it stands, the field is a gap, not zero. Filling a
        blank appends a NEW provenance record; the old missing record
        keeps its own source/value (review r3 #4). For
        OPTIONAL_NULL_FIELDS, null is an explicit decision, so
        null-vs-value conflicts in either order."""
        explicit_null = fld in OPTIONAL_NULL_FIELDS
        if value is None and not explicit_null:
            # blank never overwrites / hides a known value, but the
            # field/component must exist in raw as missing
            self.extracted.append(Extracted(fld, value, source, line))
            if fld.startswith("loads."):
                _, case, comp = fld.split(".")
                case_d = self.raw.setdefault("loads", {}).setdefault(
                    case, {})
                case_d.setdefault(comp, None)
            else:
                self.raw.setdefault(fld, None)
            return
        for prev in self.extracted:
            if prev.field != fld:
                continue
            if prev.value is None and not explicit_null:
                continue  # blank record: compare against real values
            if (prev.value is None) != (value is None) or \
                    (prev.value is not None
                     and not _same(prev.value, value)):
                self.conflicts.append(
                    f"{fld}: {prev.value!r} ({prev.source}) vs "
                    f"{value!r} ({source}) — engineer must confirm which "
                    f"governs; first value kept, verdict cannot be PASS")
                self.extracted.append(Extracted(fld, value, source, line))
                return
        self.extracted.append(Extracted(fld, value, source, line))
        if fld.startswith("loads."):
            _, case, comp = fld.split(".")
            case_d = self.raw.setdefault("loads", {}).setdefault(case, {})
            if case_d.get(comp) is None:
                case_d[comp] = value
        elif self.raw.get(fld) is None:
            self.raw[fld] = value


def _same(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= max(1e-9, 0.001 * max(abs(a), abs(b)))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


_NUM = (r"[-+]?(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
        r"(?:[eE][-+]?\d+)?")


_STRICT_NUM = re.compile(
    r"[-+]?(?:\d{1,3}(?:,\d{3})+(?:\.\d*)?|\d+(?:\.\d*)?|\.\d+)"
    r"(?:[eE][-+]?\d+)?")


def _to_float(s: str):
    """Strict whole-token number (review r3 #3): "1,000" is 1000, but
    malformed "1,00" is not 100 and "508.356oops" / "0abc" are not
    read partially — they return None (missing, never a guess)."""
    t = str(s).strip()
    if not _STRICT_NUM.fullmatch(t):
        return None
    try:
        return float(t.replace(",", ""))
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- PDF text
def pdf_text(path: Path) -> tuple[str, str]:
    """Return (text, method). Empty text = scanned/encrypted, reported.

    A method containing "truncated" means a resource limit cut the
    read short; callers must treat the source as NOT_VERIFIED.
    """
    exe = shutil.which("pdftotext")
    if exe:
        try:
            out = subprocess.run([exe, "-layout", str(path), "-"],
                                 capture_output=True, timeout=60)
            text = out.stdout.decode("utf-8", "replace")
            if text.strip():
                if len(text) > MAX_EXTRACTED_TEXT_CHARS:
                    return (text[:MAX_EXTRACTED_TEXT_CHARS],
                            "pdftotext (truncated at "
                            f"{MAX_EXTRACTED_TEXT_CHARS} chars)")
                return text, "pdftotext"
        except (OSError, subprocess.TimeoutExpired):
            pass
    text, truncated = _pdf_text_builtin_limited(
        path.read_bytes(), MAX_PDF_STREAM_BYTES,
        MAX_PDF_TOTAL_STREAM_BYTES)
    if truncated:
        return text, "builtin (truncated at stream size limit)"
    return text, "builtin"


def _pdf_text_builtin(data: bytes) -> str:
    """Minimal extractor: FlateDecode streams, Tj/TJ/'/\" text operators."""
    return _pdf_text_builtin_limited(data)[0]


def _pdf_text_builtin_limited(
        data: bytes,
        max_stream_bytes: int = MAX_PDF_STREAM_BYTES,
        max_total_bytes: int = MAX_PDF_TOTAL_STREAM_BYTES,
) -> tuple[str, bool]:
    """Bounded extractor. Returns (text, truncated).

    Decompression is capped per stream and in total, so a small
    malicious PDF cannot expand into unbounded memory use
    (decompression bomb). Anything cut short sets truncated=True.
    """
    chunks: list[str] = []
    truncated = False
    budget = max_total_bytes
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
        if budget <= 0:
            truncated = True
            break
        limit = min(max_stream_bytes, budget)
        blob = m.group(1)
        try:
            obj = zlib.decompressobj()
            out = obj.decompress(blob, limit + 1)
            if len(out) > limit or obj.unconsumed_tail:
                truncated = True
                out = out[:limit]
            blob = out
        except zlib.error:
            # Uncompressed (or corrupt) stream: cap it the same way.
            if len(blob) > limit:
                truncated = True
                blob = blob[:limit]
        budget -= len(blob)
        for s in re.findall(rb"\((?:\\.|[^\\()])*\)\s*(?:Tj|'|\")", blob):
            chunks.append(_unescape_pdf(s[1:s.rfind(b")")]))
        for arr in re.findall(rb"\[(.*?)\]\s*TJ", blob, re.S):
            parts = [_unescape_pdf(p[1:-1])
                     for p in re.findall(rb"\((?:\\.|[^\\()])*\)", arr)]
            if parts:
                chunks.append("".join(parts))
    text = "\n".join(c for c in chunks if c.strip())
    if len(text) > MAX_EXTRACTED_TEXT_CHARS:
        truncated = True
        text = text[:MAX_EXTRACTED_TEXT_CHARS]
    return text, truncated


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
        if key == "loads":
            if not isinstance(value, dict):
                data.add("loads", value, source)
                data.warnings.append(
                    f"{source}: loads is not an object — recorded, "
                    "verdict cannot be PASS")
                continue
            for case, comps in value.items():
                if not isinstance(comps, dict):
                    # numeric/other case value: every component missing
                    for comp in COMPONENTS:
                        data.add(f"loads.{case}.{comp}", None, source)
                    data.warnings.append(
                        f"{source}: load case {case} is not an object "
                        f"({comps!r}) — components missing, not zero")
                    continue
                if not any(c in comps for c in COMPONENTS):
                    # LL={} (or only unknown keys): an explicitly
                    # stated case must not vanish in a multi-file
                    # merge — every component is missing (r3 #3)
                    for comp in COMPONENTS:
                        data.add(f"loads.{case}.{comp}", None, source)
                    data.warnings.append(
                        f"{source}: load case {case} has no known "
                        "components — all components missing, not zero")
                for comp in COMPONENTS:
                    if comp not in comps:
                        continue
                    v = comps[comp]
                    if isinstance(v, bool):
                        data.add(f"loads.{case}.{comp}", None, source)
                    elif isinstance(v, (int, float)):
                        data.add(f"loads.{case}.{comp}", float(v), source)
                    elif isinstance(v, str) and _to_float(v) is not None:
                        data.add(f"loads.{case}.{comp}", _to_float(v), source)
                    else:  # null / blank / non-numeric: missing, not zero
                        data.add(f"loads.{case}.{comp}", None, source)
                for comp in comps:
                    if comp not in COMPONENTS:
                        data.warnings.append(
                            f"{source}: unknown load component "
                            f"{case}.{comp} — recorded as conflict")
                        data.conflicts.append(
                            f"loads.{case}.{comp}: unknown component "
                            f"in {source}")
            continue
        # EVERY other field goes through add() (review r2 #8):
        # pressureBasis, combinations, allowPartialContact, engineer
        # attestations and advanced fields conflict-check exactly
        # like qa/fc — file order never silently decides the verdict.
        data.add(key, value, source)


def parse_csv(text: str, source: str, data: ProjectData) -> None:
    rows = list(csv.reader(io.StringIO(text)))
    rows = [r for r in rows if r]
    if not rows:
        data.warnings.append(f"{source}: empty CSV")
        return
    header = [c.strip().lower() for c in rows[0]]
    if header and header[0] in ("case", "load case", "الحالة") and \
            any(h in COMPONENTS for h in header):
        for row in rows[1:]:
            case = row[0].strip().upper()
            if case not in LOAD_CASES:
                if case:
                    data.warnings.append(
                        f"{source}: unknown load case {case!r}")
                    data.conflicts.append(
                        f"loads.{case}: unknown load case in {source} "
                        "— verdict cannot be PASS")
                    for comp in COMPONENTS:
                        data.add(f"loads.{case}.{comp}", None, source)
                continue
            cells = {h: (row[i + 1] if i + 1 < len(row) else "")
                     for i, h in enumerate(header[1:])}
            for h in COMPONENTS:
                if h not in cells:
                    continue
                cell = cells[h]
                if cell.strip() == "":
                    # blank cell / blank row = missing, not zero (#7)
                    data.add(f"loads.{case}.{h}", None, source,
                             ",".join(row))
                    continue
                v = _to_float(cell)
                if v is None:
                    data.add(f"loads.{case}.{h}", None, source,
                             ",".join(row))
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
        key = row[0].strip()
        cell = row[1].strip() if len(row) > 1 else ""
        fld = _field_for_label(key)
        if fld is None:
            if key.upper() in LOAD_CASES:  # DL,325.133  (vertical load)
                # empty/invalid load must not vanish (r3 #3):
                # missing + warning, and no partial reads
                # (DL,"1,00" is not 100, DL,508.356oops is not a load)
                m = re.match(r"^\s*(" + _NUM + r")\s*(.*?)\s*$", cell)
                v = _to_float(m.group(1)) if m else None
                suffix = _norm_unit(m.group(2)) if m else ""
                col_unit = _norm_unit(row[2]) if len(row) > 2 else ""
                unit = col_unit or suffix
                if v is None or unit not in ("", "kn", "tf", "ton",
                                             "tonne", "t", "كيلو") \
                        or (suffix and col_unit and suffix != col_unit):
                    data.add(f"loads.{key.upper()}.fy", None, source,
                             ",".join(row))
                    data.warnings.append(
                        f"{source}: {key.upper()}.fy "
                        f"{'missing' if not cell else 'not numeric'}: "
                        f"{cell!r} — component missing, not zero")
                else:
                    if unit in ("tf", "ton", "tonne", "t"):
                        v = v * 9.80665
                    data.add(f"loads.{key.upper()}.fy", v, source,
                             ",".join(row))
                continue
            if len(row) >= 2:
                data.warnings.append(
                    f"{source}: unrecognised parameter {key!r}")
            continue
        m = re.match(r"^\s*(" + _NUM + r")\s*(.*?)\s*$", cell)
        v = _to_float(m.group(1)) if m else None
        suffix = _norm_unit(m.group(2)) if m else ""
        col_unit = _norm_unit(row[2]) if len(row) > 2 else ""
        unit = col_unit or suffix
        # malformed number ("1,00" leaves suffix ",00"), junk suffix
        # ("508.356oops"), unknown/conflicting unit: missing, never
        # a partial read (r3 #3)
        if v is None or unit not in _FIELD_UNITS.get(fld, ("",)) \
                or (suffix and col_unit and suffix != col_unit):
            data.add(fld, None, source, ",".join(row))
            data.warnings.append(f"{source}: {key} not numeric: {cell!r}")
        else:
            data.add(fld,
                     _convert_unit(fld, v, unit,
                                   heuristic=key.lower() != fld.lower()),
                     source, ",".join(row))


def _field_for_label(label: str):
    lab = label.strip().lower()
    for fld, aliases in FIELD_ALIASES.items():
        if lab in (a.lower() for a in aliases):
            return fld
    return None


_MM_FIELDS = ("bMm", "lMm", "hMm", "pedestalBMm", "pedestalLMm",
              "foundingDepthMm", "coverMm", "pedestalOffsetXMm",
              "pedestalOffsetZMm", "barDiaXMm", "barDiaZMm")


def _norm_unit(unit: str) -> str:
    return ((unit or "").strip().lower().replace("²", "2")
            .replace("³", "3").replace("^", "").replace(" ", "")
            .replace("·", "").rstrip("."))


_UNIT_TOKENS = {
    "kn", "knm", "kn·m", "kn-m", "kn.m", "tf", "ton", "tonne", "t",
    "kpa", "mpa", "n/mm2", "kn/m2", "t/m2", "ton/m2", "tf/m2",
    "kn/m3", "mm", "cm", "m", "metre", "metres", "meter", "meters",
    "ft", "feet", "in", "inch", "inches", "psi", "ksf", "psf",
    "kip", "kips", "lb", "lbs", "tons", "tonnes",
    "مم", "سم", "متر", "كيلو",
}


def _malformed_attempt(sep: str, rest: str,
                       empty_is_malformed: bool = False) -> bool:
    """An explicit assignment attempt, not a prose heading:
    "qa = abc" / "DL: 1,00" / "DL:" are malformed values, while
    "Bearing capacity:" / "DL: dead load case" are headings.
    A non-numeric value carrying a unit ("LL: abc kN") is an
    assignment attempt too — it must be recorded missing, never
    dropped as a heading (follow-up review #2)."""
    rest = (rest or "").strip()
    if sep == "=":
        return True
    if not rest:
        return empty_is_malformed
    tokens = [t.strip(".,;:()").lower().replace("²", "2")
              .replace("³", "3") for t in rest.split()]
    if len(tokens) >= 2 and any(t in _UNIT_TOKENS for t in tokens[1:]):
        return True
    return rest[0].isdigit() or rest[0] in "+-." \
        or len(rest.split()) == 1


_LENGTH_UNITS = ("", "mm", "مم", "cm", "سم", "m", "meter", "meters",
                 "metre", "metres", "متر")
# units accepted per field; anything else attached to a value makes
# it malformed (missing + warning), never silently ignored (r3 #3)
_FIELD_UNITS = {fld: _LENGTH_UNITS for fld in _MM_FIELDS}
_FIELD_UNITS.update({
    "qaKpa": ("", "kpa", "kn/m2", "mpa", "n/mm2", "t/m2", "ton/m2",
              "tonne/m2", "tf/m2"),
    "fcMpa": ("", "mpa", "n/mm2", "kpa"),
    "fyMpa": ("", "mpa", "n/mm2", "kpa"),
    "gammaSoilKnM3": ("", "kn/m3"),
    "gammaConcreteKnM3": ("", "kn/m3"),
    "frictionMu": ("", "-"),
    "lambdaConcrete": ("", "-"),
    "requiredFsSliding": ("", "-"),
    "requiredFsOverturning": ("", "-"),
})


def _convert_unit(fld: str, v: float, unit: str,
                  heuristic: bool = True) -> float:
    """Explicit units always convert (review r2 #9): 0.5 m offset is
    500 mm, qa in t/m² is converted in every format. The <20 => metres
    heuristic applies only to main dimensions without a unit AND only
    under a non-canonical label (r3 #3): "footing width = 2.6" is
    2600 mm, but canonical "bMm = 10" is already mm and stays 10."""
    u = _norm_unit(unit)
    if fld in _MM_FIELDS:
        if u in ("m", "meter", "meters", "metre", "metres", "متر"):
            return v * 1000.0
        if u in ("cm", "سم"):
            return v * 10.0
        if (heuristic and not u
                and fld in ("bMm", "lMm", "hMm", "pedestalBMm",
                            "pedestalLMm", "foundingDepthMm")
                and 0 < abs(v) < 20):
            return v * 1000.0
    if fld == "qaKpa":
        if u in ("t/m2", "ton/m2", "tonne/m2", "tf/m2"):
            return v * 9.80665
        if u in ("mpa", "n/mm2"):
            return v * 1000.0
    if fld in ("fcMpa", "fyMpa") and u == "kpa":
        return v / 1000.0
    return v


# a number/unit immediately followed by a letter or by ,digit/.digit
# is malformed ("508.356oops", "0abc", "1,00"), never a partial read;
# a sentence period or list comma after it stays valid (r3 #3)
_NUM_END = r"(?![A-Za-z0-9_\u0600-\u06FF])(?![.,]\d)"
_UNIT_TXT = (r"(t/m²|t/m2|ton/m2|tonne/m2|tf/m2|kN/m²|kN/m2|N/mm²|"
             r"N/mm2|kPa|MPa|"
             r"kN/m³|kN/m3|metres|metre|meters|meter|cm|mm|m\b|"
             r"متر|مم|سم)?")
_LABEL_PATTERNS = []
_LABEL_MALFORMED = []
for _fld, _aliases in FIELD_ALIASES.items():
    for _a in _aliases:
        # Label must be a whole token, not a substring of another word:
        # "discover 75 mm" must not extract coverMm=75 (owner review
        # 2026-12-12). The value must follow the label on the same line.
        _LABEL_PATTERNS.append((_fld, _a, re.compile(
            r"(?<![A-Za-z0-9_])" + re.escape(_a) +
            r"(?![A-Za-z0-9_])\s*(?:=|:|is|هو)?\s*(" + _NUM + r")\s*"
            + _UNIT_TXT + _NUM_END,
            re.I)))
        # explicit "label = <junk/empty>" is missing + warning,
        # not silently dropped (r3 #3)
        _LABEL_MALFORMED.append((_fld, _a, re.compile(
            r"(?<![A-Za-z0-9_])" + re.escape(_a) +
            r"(?![A-Za-z0-9_])\s*(=|:)\s*(\S.*)?$", re.I)))


# Words that may legitimately follow a unit-less value in prose
# ("qa = 170 approx", "cover = 75 clear", "bMm = 2500 and ...").
# Any other word immediately after the number is a purported unit:
# unsupported/malformed units ("0.5 ft", "0.5 mXYZ") make the value
# missing + warning, never silently mm (follow-up review #3).
_TRAILING_PROSE = {
    "approx", "approximately", "clear", "thick", "minimum", "min",
    "maximum", "max", "assumed", "typical", "nominal", "gross",
    "net", "allowable", "and", "or", "at", "for", "per", "with",
    "تقريباً", "تقريبا", "و",
}


def _unknown_trailing_unit(line: str, end: int) -> str:
    """First word after a matched value, if it looks like an
    unsupported unit (empty string when the trailing text is prose,
    punctuation, or a parenthetical)."""
    rest = line[end:].strip()
    m = re.match(r"([A-Za-z\u0600-\u06FF][A-Za-z0-9\u0600-\u06FF]*)",
                 rest)
    if not m or m.group(1).lower() in _TRAILING_PROSE:
        return ""
    return m.group(1)


def _unsupported_unit_word(line: str, end: int, allowed) -> str:
    """Trailing word after a dimension/load value when it is a known
    but unsupported unit ("footing 2.6x2.6 ft", "DL: 325 m") or a
    malformed unit ("mXYZ"); ordinary prose after the value is fine."""
    word = _unknown_trailing_unit(line, end)
    if not word or word.lower() in allowed \
            or word.lower() in COMPONENTS \
            or word.upper() in LOAD_CASES:
        return ""
    if word.lower() in _UNIT_TOKENS or re.fullmatch(
            r"(?:mm|cm|m|ft|in|kn|kpa|mpa)[A-Za-z]+", word, re.I):
        return word
    return ""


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
                      r"(?:\s*[x×]\s*(" + _NUM + r"))?\s*"
                      r"(metres|metre|meters|meter|mm|cm|m\b|مم|سم|متر)?"
                      + _NUM_END,
                      line, re.I)
        if m:
            unit = m.group(4) or ""
            bad = "" if unit else _unsupported_unit_word(
                line, m.end(), _LENGTH_UNITS)
            for fld, g in zip(("bMm", "lMm", "hMm"), m.groups()[:3]):
                if g:
                    data.add(fld, None if bad else _convert_unit(
                        fld, _to_float(g), unit), source, line)
            if bad:
                data.warnings.append(
                    f"{source}: footing dimension unit {bad!r} not "
                    f"supported in line {line!r} — missing, not guessed")
            continue
        m = re.search(r"(?:pedestal|column|رقبة|عمود)[^0-9]{0,20}"
                      r"(" + _NUM + r")\s*[x×]\s*(" + _NUM + r")"
                      r"\s*(metres|metre|meters|meter|mm|cm|m\b|مم|سم|متر)?"
                      + _NUM_END, line, re.I)
        if m:
            unit = m.group(3) or ""
            bad = "" if unit else _unsupported_unit_word(
                line, m.end(), _LENGTH_UNITS)
            data.add("pedestalBMm", None if bad else _convert_unit(
                "pedestalBMm", _to_float(m.group(1)), unit), source, line)
            data.add("pedestalLMm", None if bad else _convert_unit(
                "pedestalLMm", _to_float(m.group(2)), unit), source, line)
            if bad:
                data.warnings.append(
                    f"{source}: pedestal dimension unit {bad!r} not "
                    f"supported in line {line!r} — missing, not guessed")
            continue
        # load line: DL Fy=325.133 Fx=0 Mz=120  /  DL: 325.133 kN
        m = re.match(r"[-*]?\s*(" + "|".join(LOAD_CASES) + r")\b(.*)",
                     line, re.I)
        if m:
            case, rest = m.group(1).upper(), m.group(2)
            comp_matches = list(re.finditer(
                r"\b(fx|fy|fz|mx|my|mz)\s*=\s*(" + _NUM + r")"
                r"(?:\s*(?:kN(?:[·.\-/]?m)?|tf|tonne|ton|t\b|كيلو))?"
                + _NUM_END, rest, re.I))
            comps = [(m.group(1), m.group(2)) for m in comp_matches]
            named = re.findall(r"\b(fx|fy|fz|mx|my|mz)\s*=", rest, re.I)
            if named:
                # "Fy=325 ft": unsupported unit after the value is
                # missing, never silently kN (follow-up #3)
                bad_comps = {m.group(1).lower() for m in comp_matches
                             if _unsupported_unit_word(
                                 rest, m.end(),
                                 ("kn", "tf", "ton", "tonne", "t",
                                  "كيلو"))}
                found = {c.lower(): v for c, v in comps
                         if c.lower() not in bad_comps}
                for comp in dict.fromkeys(c.lower() for c in named):
                    if comp in found:
                        data.add(f"loads.{case}.{comp}",
                                 _to_float(found[comp]), source, line)
                    else:
                        # Fy= blank/invalid/malformed (Fy=0abc,
                        # Fy=508.356oops, Fy=1,00) is missing +
                        # warning, never a partial read (r3 #3)
                        data.add(f"loads.{case}.{comp}", None, source, line)
                        data.warnings.append(
                            f"{source}: {case}.{comp} not numeric in "
                            f"line {line!r} — component missing, "
                            "not zero")
            else:
                # Only "DL: 325" / "DL = 325" is a bare vertical load.
                # "LL qa=500" is NOT LL.fy=500 and NOT qaKpa=500: a
                # spec token on a load line counts for neither field
                # (owner review 2026-12-12).
                m2 = re.match(r"\s*[:=]\s*(" + _NUM + r")\s*"
                              r"(kN|tf|tonne|ton|t\b|كيلو)?" + _NUM_END,
                              rest, re.I)
                bad = _unsupported_unit_word(
                    rest, m2.end(), ("kn", "tf", "ton", "tonne", "t",
                                      "كيلو")) if m2 else ""
                if m2 and bad:
                    data.add(f"loads.{case}.fy", None, source, line)
                    data.warnings.append(
                        f"{source}: {case}.fy unit {bad!r} not "
                        f"supported in line {line!r} — component "
                        "missing, not guessed as kN")
                elif m2:
                    v = _to_float(m2.group(1))
                    if (m2.group(2) or "").lower() in ("tf", "tonne",
                                                       "ton", "t"):
                        v = v * 9.80665
                    data.add(f"loads.{case}.fy", v, source, line)
                elif (m3 := re.match(r"\s*([:=])\s*(.*)$", rest)) and \
                        _malformed_attempt(m3.group(1), m3.group(2),
                                           empty_is_malformed=True):
                    # bare malformed/empty load (DL: abc, DL: 1,00,
                    # DL:) must not vanish: missing + warning (r3 #3)
                    data.add(f"loads.{case}.fy", None, source, line)
                    data.warnings.append(
                        f"{source}: {case}.fy not numeric in line "
                        f"{line!r} — component missing, not zero")
            continue
        for key in ("clConfirmedDeadType", "allowPartialContact",
                    "includeSelfWeight", "includeBackfill",
                    "settlementVerifiedByEngineer",
                    "groundwaterVerifiedByEngineer"):
            m = re.search(key + r"\s*[:=]\s*(.*)$", line, re.I)
            if m:
                v = m.group(1).strip().strip(",;").lower()
                if v in ("true", "false", "yes", "no"):
                    data.add(key, v in ("true", "yes"), source, line)
                else:
                    # explicit empty/invalid boolean must not vanish
                    # and leave an earlier value governing
                    data.conflicts.append(
                        f"{key}: invalid/empty value "
                        f"{m.group(1).strip()!r} in {source} — "
                        "verdict cannot be PASS")
                    data.warnings.append(
                        f"{source}: {key} value not true/false in "
                        f"line {line!r}")
                    data.extracted.append(
                        Extracted(key, m.group(1).strip(), source, line))
        for key in ("settlementVerificationRef",
                    "groundwaterVerificationRef"):
            m = re.search(key + r"\s*[:=]\s*(.*)$", line, re.I)
            if m:
                # Empty ref is recorded (follow-up #4): it conflicts
                # with an earlier stated ref in either order, exactly
                # like JSON "", instead of leaving the old ref active.
                v = m.group(1).strip().strip(",;")
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                    v = v[1:-1].strip()
                data.add(key, v, source, line)
        m = re.search(r"autoCriterion\s*[:=]\s*(.*)$", line, re.I)
        if m:
            # Recorded verbatim (even garbage/empty) so engine
            # validation rejects it instead of defaulting (follow-up #5)
            data.add("autoCriterion",
                     m.group(1).strip().strip(",;").strip("\"'"),
                     source, line)
        m = re.search(r"pressureBasis\s*[:=]\s*(.*)$", line, re.I)
        if m:
            v = m.group(1).strip().strip(",;").upper()
            if v in ("GROSS", "NET"):
                data.add("pressureBasis", v, source, line)
            else:
                data.conflicts.append(
                    f"pressureBasis: invalid/empty value "
                    f"{m.group(1).strip()!r} in {source} — "
                    "verdict cannot be PASS")
                data.warnings.append(
                    f"{source}: pressureBasis not GROSS/NET in "
                    f"line {line!r}")
                data.extracted.append(Extracted(
                    "pressureBasis", m.group(1).strip(), source, line))
        if re.search(r"\bAUTO\b", line):
            data.add("mode", "AUTO", source, line)
        elif re.search(r"\bMANUAL\b", line):
            data.add("mode", "MANUAL", source, line)
        for fld, alias, pat in _LABEL_PATTERNS:
            m = pat.search(line)
            if m:
                unit = m.group(2) or ""
                trailing = "" if unit else _unknown_trailing_unit(
                    line, m.end())
                if trailing:
                    # "pedestalOffsetXMm = 0.5 ft" / "0.5 mXYZ":
                    # unsupported unit is never ignored (follow-up #3)
                    data.add(fld, None, source, line)
                    data.warnings.append(
                        f"{source}: {alias} unit {trailing!r} not "
                        f"supported for {fld} in line {line!r} — "
                        "missing, not guessed as mm")
                elif _norm_unit(unit) not in _FIELD_UNITS.get(fld, ("",)):
                    data.add(fld, None, source, line)
                    data.warnings.append(
                        f"{source}: {alias} unit {unit!r} not valid "
                        f"for {fld} in line {line!r} — missing, "
                        "not guessed")
                else:
                    # canonical label (bMm=10) is already in the
                    # field's unit: no metres heuristic (r3 #3)
                    data.add(fld,
                             _convert_unit(
                                 fld, _to_float(m.group(1)), unit,
                                 heuristic=alias.lower() != fld.lower()),
                             source, line)
                break
        else:
            # explicit "label = junk/empty" (qa = 1,00, fy = 0abc):
            # missing + warning instead of vanishing / partial read.
            # Longest alias wins so "concrete cover" beats "cover".
            bad = [(len(alias), fld, alias)
                   for fld, alias, pat in _LABEL_MALFORMED
                   for m in [pat.search(line)]
                   if m and _malformed_attempt(m.group(1),
                                               m.group(2) or "")]
            if bad:
                _, fld, alias = max(bad)
                data.add(fld, None, source, line)
                data.warnings.append(
                    f"{source}: {alias} not numeric in line {line!r} "
                    "— missing, not zero")


PARSERS = {".json": "json", ".csv": "csv", ".txt": "text", ".md": "text",
           ".pdf": "pdf"}


def _source_names(paths) -> list[str]:
    """Provenance names (r3 #4): a unique basename stays bare
    ("geotech.pdf"); files sharing a basename are distinguished by
    the shortest parent suffix that tells them apart
    ("a/spec.txt" vs "b/spec.txt"), so extracted/conflict sources
    never collide."""
    paths = [Path(p) for p in paths]
    names = [p.name or str(p) for p in paths]
    for i, path in enumerate(paths):
        dup = [j for j, p in enumerate(paths) if p.name == path.name]
        if len(dup) < 2:
            continue
        parts = path.parts
        for depth in range(2, len(parts) + 1):
            cand = "/".join(parts[-depth:])
            if all("/".join(paths[j].parts[-depth:]) != cand
                   for j in dup if j != i):
                names[i] = cand
                break
        else:
            names[i] = str(path)
    # identical paths repeated: number the occurrences
    counts = {n: names.count(n) for n in names}
    seen: dict[str, int] = {}
    for i, name in enumerate(names):
        if counts[name] > 1:
            seen[name] = seen.get(name, 0) + 1
            names[i] = f"{name} (#{seen[name]})"
    return names


def read_project_files(paths) -> ProjectData:
    """Merge project files into one footing input with full provenance."""
    data = ProjectData()
    paths = list(paths)
    for p, source in zip(paths, _source_names(paths)):
        path = Path(p)
        data.sources.append(source)
        if not path.exists():
            data.warnings.append(f"{source}: file not found")
            continue
        try:
            size = path.stat().st_size
        except OSError as e:
            data.warnings.append(f"{source}: cannot stat file: {e}")
            data.gaps.append(f"{source}: unreadable — NOT_VERIFIED")
            continue
        if size > MAX_INPUT_FILE_BYTES:
            data.warnings.append(
                f"{source}: file is {size} bytes, over the "
                f"{MAX_INPUT_FILE_BYTES}-byte limit — skipped")
            data.gaps.append(
                f"{source}: oversized file skipped, contents not "
                "reviewed — NOT_VERIFIED")
            continue
        kind = PARSERS.get(path.suffix.lower())
        if kind is None:
            data.warnings.append(
                f"{source}: unsupported type {path.suffix} "
                f"(supported: JSON, CSV, TXT, MD, PDF)")
            continue
        if kind == "pdf":
            text, method = pdf_text(path)
            if "truncated" in method:
                data.gaps.append(
                    f"{source}: PDF read truncated at a size limit, "
                    "contents only partially reviewed — NOT_VERIFIED")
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
        if raw.get(fld) is None:
            data.gaps.append(f"{fld}: not found in any project file")
    loads = raw.get("loads") or {}
    if not loads:
        data.gaps.append("loads: no load cases found in any project file")
    elif "DL" not in loads:
        data.gaps.append("loads.DL: dead load case missing")
    for case, comps in loads.items():
        if not isinstance(comps, dict):
            data.gaps.append(f"loads.{case}: not an object")
            continue
        for comp in COMPONENTS:
            if comps.get(comp) is None:
                data.gaps.append(
                    f"loads.{case}.{comp}: component missing "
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
    if loads and all(abs(c.get("fy") or 0) == 0 for c in loads.values()
                     if isinstance(c, dict) and c.get("fy") is not None) \
            and any(isinstance(c, dict) and c.get("fy") is not None
                    for c in loads.values()):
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
        result.overall = "NOT_VERIFIED"
        if result.computed_overall == "PASS":
            result.computed_overall = "NOT_VERIFIED"
    data.gaps.extend(g for g in engine_gaps if g not in data.gaps)
    return overall, result, data
