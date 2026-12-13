"""Industrial Review Agent — Archil v0.1 CLI.

Usage:
    python3 -m industrial_review_agent examples/regression.json
    python3 -m industrial_review_agent examples/regression.json --json
    python3 -m industrial_review_agent examples/regression.json -o reports/out.md

Reads one isolated-footing project (same JSON schema as Footing Design Pro),
lists input gaps, runs the footing checks, and prints a one-page report:
overall PASS / FAIL / NOT_VERIFIED with demand, capacity, governing
combination, reasons and assumptions. Settlement and groundwater are not
computed by the engine: they stay NOT_VERIFIED (not performed) and block
an Overall PASS until the engineer attests an external verification with
a reference; the computed-checks verdict is always shown separately.
Preliminary review aid only — not a substitute for the responsible
engineer's design.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from .engine_port import design
from .project_files import review as review_files


def fmt(v, unit=""):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "—"
    return f"{v:,.2f}{(' ' + unit) if unit else ''}"


def _json_safe(obj):
    """Strict JSON: NaN/Infinity become null (review r2 #13)."""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    return obj


def _dim(v):
    return f"{v:.0f}" if isinstance(v, (int, float)) and math.isfinite(v) else "—"


def fmt_capacity(c):
    # Uplift/contact is a sign condition (qmin >= 0 / N >= 0), not a
    # numeric capacity: show "≥ 0" instead of a confusing 0.00.
    if c["id"] == "uplift" and c["capacity"] == 0:
        return f"≥ 0 {c['unit']}".strip()
    return fmt(c["capacity"], c["unit"])


ICONS = {"PASS": "✅", "FAIL": "❌", "NOT_VERIFIED": "⚠️", "NA": "➖"}

HIGH_UTILIZATION = 0.90


def check_utilization(c):
    """Demand/capacity ratio for a check dict, or None if not numeric.

    FS checks invert the ratio (capacity is the required minimum FS).
    Sign-condition checks (e.g. uplift, capacity 0) have no ratio.
    """
    if c["demand"] is None or not c["capacity"]:
        return None
    if c["unit"] == "FS":
        return c["capacity"] / c["demand"] if c["demand"] else None
    return c["demand"] / c["capacity"]


def _robustness_advice(c) -> str:
    cid = c["id"]
    if cid.startswith("shear") or cid == "punching":
        return "increasing bw or h"
    if cid == "bearing":
        return "increasing the plan dimensions (B/L)"
    if cid.startswith("development"):
        return "increasing the available anchorage length (plan dimension)"
    if cid in ("sliding", "overturning"):
        return "increasing the footing plan size/weight"
    if cid.startswith("flexure"):
        return "increasing h or the reinforcement"
    return "increasing the relevant footing dimensions/capacity"


def margin_warnings(checks) -> list[str]:
    """Explicit warning for every check at >= 90% utilization, so a
    near-limit result is never hidden behind a plain PASS."""
    out = []
    for c in checks:
        if c["status"] == "NA":
            continue
        ratio = check_utilization(c)
        if ratio is None or ratio < HIGH_UTILIZATION:
            continue
        pct = f"{ratio * 100:.0f}%"
        advice = _robustness_advice(c)
        if c["status"] == "PASS":
            out.append(
                f"⚠️ {c['title']} utilization {pct} — technically PASS "
                f"but with minimal margin. Engineer may consider "
                f"{advice} for robustness.")
        else:
            out.append(
                f"⚠️ {c['title']} utilization {pct} — {c['status']} "
                f"with minimal or exceeded margin. Engineer should "
                f"consider {advice} for robustness.")
    return out


NOT_PERFORMED_MISSING = {
    "settlement": "settlement: no soil profile / compressibility / "
                  "settlement limit",
    "groundwater": "groundwater: no groundwater table depth",
}


def not_performed_missing(checks) -> list[str]:
    """Missing-data lines for checks not performed (settlement /
    groundwater), so "Missing inputs: none" never hides them
    (owner review 2026-12-12)."""
    return [NOT_PERFORMED_MISSING[c["id"]] for c in checks
            if c["id"] in NOT_PERFORMED_MISSING
            and c["status"] == "NOT_VERIFIED"]


def verdict_line(result, gaps, overall=None) -> str:
    # One headline, no repetition (owner review 2026-12-12):
    #   Overall: NOT_VERIFIED (2 checks not performed) ·
    #   computed: 10 PASS / 3 NA · 2250×2650×500 mm
    # Computed counts exclude the not-performed checks, which are
    # accounted for once, in the Overall parenthesis.
    overall = overall or result.overall
    counts = {}
    for c in result.checks:
        if c.id in NOT_PERFORMED_MISSING and c.status == "NOT_VERIFIED":
            continue
        counts[c.status] = counts.get(c.status, 0) + 1
    computed = " / ".join(f"{counts[k]} {k}" for k in
                          ("PASS", "FAIL", "NOT_VERIFIED", "NA")
                          if counts.get(k))
    n = len(result.not_performed)
    suffix = (f" ({n} check{'s' if n != 1 else ''} not performed)"
              if n else "")
    line = (f"{ICONS.get(overall, '')} **Overall: {overall}{suffix}**"
            f" · computed: {computed}"
            f" · {_dim(result.b_mm)}×{_dim(result.l_mm)}×{_dim(result.h_mm)} mm")
    if gaps:
        line += f" · ⚠️ {len(gaps)} input gaps"
    return line


def render(name: str, result, gaps: list[str], overall=None) -> str:
    r = result.as_dict()
    lines = [
        f"# 🏗️ Industrial Review Agent — footing check: {name}",
        "",
        verdict_line(result, gaps, overall=overall)
        + ("  _(preliminary)_" if r["preliminary"] else ""),
        "",
        "## Input gaps / assumptions forced by missing data",
    ]
    missing_np = not_performed_missing(r["checks"])
    if gaps:
        lines += [f"- {g}" for g in gaps]
    elif missing_np:
        lines += ["- none for computed checks"]
    else:
        lines += ["- none"]
    lines += [f"- {m}" for m in missing_np]
    lines += ["", "## Checks", "",
              "| Check | Status | Demand | Capacity | Use | Combination | Reason |",
              "|---|---|---|---|---|---|---|"]
    for c in r["checks"]:
        ratio = check_utilization(c)
        use = f"{ratio * 100:.0f}%" if ratio is not None else "—"
        lines.append(
            f"| {c['title']} | {ICONS.get(c['status'], '')} {c['status']} "
            f"| {fmt(c['demand'], c['unit'])} "
            f"| {fmt_capacity(c)} | {use} "
            f"| {c['combination'] or '—'} | {c['reason']} |")
    not_done = [c for c in r["checks"]
                if c["id"] in ("settlement", "groundwater")
                and c["status"] == "NOT_VERIFIED"]
    lines += ["", "## Checks not performed by this engine"]
    if not_done:
        lines += [f"- ⚠️ {c['title']}: NOT VERIFIED — {c['reason']}"
                  for c in not_done]
        lines += ["- The computed-checks verdict above does not cover "
                  "these; Overall cannot be PASS until they are closed."]
    else:
        lines += ["- none outstanding — settlement and groundwater are "
                  "closed by engineer-attested external verification "
                  "(see checks table for references)."]
    lines += ["", "## High-utilization warnings (≥ 90%)"]
    lines += [f"- {w}" for w in margin_warnings(r["checks"])] or ["- none"]
    if r["reinforcement"]:
        lines += ["", "## Reinforcement (bottom)"]
        for x in r["reinforcement"]:
            lines.append(
                f"- {x['direction']}: {x['barCount']}Ø{x['barDiaMm']:.0f} "
                f"@ {x['spacingMm']:.0f} mm — As,req {x['asRequiredMm2']:.0f} mm², "
                f"provided {x['asProvidedMm2']:.0f} mm² ({x['status']}). {x['note']}")
    if r["trials"]:
        acc = [t for t in r["trials"] if t["accepted"]]
        lines += ["", f"## AUTO trials ({len(r['trials'])} recorded, "
                      f"{len(acc)} accepted)"]
        for t in r["trials"][-3:]:
            lines.append(
                f"- {t['bMm']:.0f}×{t['lMm']:.0f}×{t['hMm']:.0f} mm, "
                f"qmax={fmt(t['qMaxKpa'], 'kPa')}, "
                f"{'ACCEPTED' if t['accepted'] else 'rejected: ' + t['rejectionReason']}")
    lines += ["", "## Combinations used"]
    for c in r["combinationsUsed"]:
        if not isinstance(c, dict):
            lines.append(f"- invalid combination: {c!r}"); continue
        fac = c.get("factors") if isinstance(c.get("factors"), dict) else {}
        lines.append(f"- {c.get('id','?')} ({c.get('level','?')}): " +
                     ", ".join(f"{k}×{v}" for k, v in fac.items()))
    lines += ["", "## Notes / limits"]
    lines += [f"- {n}" for n in r["notes"]]
    lines += ["",
              "_Preliminary review aid. Unsupported or missing required input "
              "never produces PASS. Final design remains with the responsible "
              "engineer._", ""]
    return "\n".join(lines)


def render_review(overall, result, data) -> str:
    headline = verdict_line(result, [], overall=overall)
    lines = [f"# 🏗️ Industrial Review Agent — project review",
             "", headline,
             "", "## Sources"]
    lines += [f"- {s}" for s in data.sources]
    lines += ["", "## Contradictions (must be resolved by the engineer)"]
    lines += [f"- ⚠️ {c}" for c in data.conflicts] or ["- none"]
    lines += ["", "## Missing inputs"]
    missing_np = not_performed_missing(
        [c.as_dict() if hasattr(c, "as_dict") else vars(c)
         for c in result.checks])
    if data.gaps:
        lines += [f"- ⚠️ {g}" for g in data.gaps]
    elif missing_np:
        lines += ["- none for computed checks"]
    else:
        lines += ["- none"]
    lines += [f"- ⚠️ {m}" for m in missing_np]
    if data.warnings:
        lines += ["", "## File notes"]
        lines += [f"- {w}" for w in data.warnings]
    lines += ["", "## Assumptions / conflict-check scope",
              "- Contradiction check scope: the same field stated with "
              "different values across files, sanity conflicts inside the "
              "merged data, and input/output bottom-bar diameter mismatch "
              "(specified barDiaXMm/barDiaZMm vs provided bars). It does "
              "not compare values that appear in only one file against "
              "external documents.",
              "- barDiaXMm/barDiaZMm are the footing BOTTOM (mat) bar "
              "diameters in X/Z, not pedestal bars; the engine provides "
              "exactly those diameters or fails explicitly."]
    auto = str(data.raw.get("mode", "")).upper() == "AUTO"
    lines += ["", "## Extracted inputs (provenance)"]
    if auto:
        lines += ["",
                  f"_bMm/lMm/hMm below are the initial spec (pre-AUTO); "
                  f"AUTO selected {result.b_mm:.0f}×{result.l_mm:.0f}×"
                  f"{result.h_mm:.0f} mm._"]
    lines += ["", "| Field | Value | Source |", "|---|---|---|"]
    for e in data.extracted:
        label = e.field + (" (initial spec, pre-AUTO)"
                           if auto and e.field in ("bMm", "lMm", "hMm")
                           else "")
        lines.append(f"| {label} | {e.value} | {e.source} |")
    lines += ["", render(data.raw.get("name", "Merged project files"),
                           result, [], overall=overall)]
    return "\n".join(lines)


def _configure_stdio() -> None:
    """Force UTF-8 output so emoji/×/Ø never crash on a Windows
    cp1252 console (UnicodeEncodeError, external review 2026-12-14).
    errors="replace" keeps printing alive on any exotic stream."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def main(argv=None) -> int:
    _configure_stdio()
    ap = argparse.ArgumentParser(prog="industrial-review-agent")
    ap.add_argument("project", nargs="*",
                    help="project file(s): JSON, or several real project "
                         "files (PDF/TXT/MD/CSV/JSON) merged for review")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    ap.add_argument("--summary", action="store_true",
                    help="print only the one-line verdict")
    ap.add_argument("--demo", action="store_true",
                    help="run both bundled examples (regression + warehouse wind)")
    ap.add_argument("-o", "--output", help="also write the Markdown report here")
    args = ap.parse_args(argv)

    if args.demo:
        root = Path(__file__).resolve().parent.parent / "examples"
        # Expected (overall, computed-checks): regression computed
        # checks PASS but Overall NOT_VERIFIED — settlement and
        # groundwater are not performed by the engine and no external
        # verification is attested in the example; warehouse computed
        # NOT_VERIFIED too (top steel, partial contact in 0.9D+W).
        # Documented behaviour, not a failure of the demo itself.
        expected = {"regression.json": ("NOT_VERIFIED", "PASS"),
                    "warehouse-wind.json": ("NOT_VERIFIED", "NOT_VERIFIED")}
        ok = True
        for name in ("regression.json", "warehouse-wind.json"):
            raw = json.loads((root / name).read_text(encoding="utf-8"))
            result, gaps = design(raw)
            print(f"{raw.get('name', name)}")
            print("  " + verdict_line(result, gaps).replace("**", ""))
            ok = ok and (result.overall, result.computed_overall) \
                == expected[name]
        return 0 if ok else 1
    if not args.project:
        ap.error("give project file(s), or use --demo")
    if len(args.project) > 1 or not args.project[0].lower().endswith(".json"):
        overall, result, data = review_files(args.project)
        if args.json:
            payload = result.as_dict()
            payload.update(overall=overall, sources=data.sources,
                           extracted=[vars(e) for e in data.extracted],
                           conflicts=data.conflicts, gaps=data.gaps,
                           warnings=data.warnings)
            print(json.dumps(_json_safe(payload), indent=2,
                           ensure_ascii=False, allow_nan=False))
        elif args.summary:
            print(verdict_line(result, [], overall=overall)
                  .replace("**", "")
                  .split(" ", 1)[-1]
                  + f" · {len(data.conflicts)} conflicts"
                  + f" · {len(data.gaps)} gaps")
        else:
            report = render_review(overall, result, data)
            print(report)
            if args.output:
                Path(args.output).write_text(report, encoding="utf-8")
        return 0 if overall == "PASS" else 1
    try:
        raw = json.loads(Path(args.project[0]).read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"error: file not found: {args.project[0]}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"error: invalid JSON in {args.project[0]}: {e}", file=sys.stderr)
        return 2
    result, gaps = design(raw)
    if args.json:
        payload = result.as_dict()
        payload["inputGaps"] = gaps
        print(json.dumps(_json_safe(payload), indent=2,
                           ensure_ascii=False, allow_nan=False))
    elif args.summary:
        print(verdict_line(result, gaps).replace("**", ""))
    else:
        name = raw.get("name", "Untitled footing") \
            if isinstance(raw, dict) else "Invalid project (not an object)"
        report = render(str(name), result, gaps)
        print(report)
        if args.output:
            Path(args.output).write_text(report, encoding="utf-8")
    return 0 if result.overall == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
