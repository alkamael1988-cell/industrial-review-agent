"""Industrial Review Agent — Archil v0.1 CLI.

Usage:
    python3 -m industrial_review_agent examples/regression.json
    python3 -m industrial_review_agent examples/regression.json --json
    python3 -m industrial_review_agent examples/regression.json -o reports/out.md

Reads one isolated-footing project (same JSON schema as Footing Design Pro),
lists input gaps, runs the footing checks, and prints a one-page report:
overall PASS / FAIL / NOT_VERIFIED with demand, capacity, governing
combination, reasons and assumptions. Preliminary review aid only — not a
substitute for the responsible engineer's design.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine_port import design


def fmt(v, unit=""):
    if v is None:
        return "—"
    return f"{v:,.2f}{(' ' + unit) if unit else ''}"


ICONS = {"PASS": "✅", "FAIL": "❌", "NOT_VERIFIED": "⚠️", "NA": "➖"}


def verdict_line(result, gaps) -> str:
    counts = {}
    for c in result.checks:
        counts[c.status] = counts.get(c.status, 0) + 1
    parts = [f"{ICONS.get(k, '')} {v} {k}" for k, v in sorted(counts.items())]
    return (f"{ICONS.get(result.overall, '')} **{result.overall}** · "
            f"{result.b_mm:.0f}×{result.l_mm:.0f}×{result.h_mm:.0f} mm · "
            + " · ".join(parts)
            + (f" · ⚠️ {len(gaps)} input gap(s)" if gaps else " · no input gaps"))


def render(name: str, result, gaps: list[str]) -> str:
    r = result.as_dict()
    lines = [
        f"# 🏗️ Industrial Review Agent — footing check: {name}",
        "",
        verdict_line(result, gaps)
        + ("  _(preliminary)_" if r["preliminary"] else ""),
        "",
        "## Input gaps / assumptions forced by missing data",
    ]
    lines += [f"- {g}" for g in gaps] or ["- none"]
    lines += ["", "## Checks", "",
              "| Check | Status | Demand | Capacity | Use | Combination | Reason |",
              "|---|---|---|---|---|---|---|"]
    for c in r["checks"]:
        use = "—"
        if c["demand"] is not None and c["capacity"]:
            # FS checks: capacity is the required minimum, invert the ratio.
            ratio = (c["capacity"] / c["demand"] if c["unit"] == "FS"
                     else c["demand"] / c["capacity"])
            use = f"{ratio * 100:.0f}%"
        lines.append(
            f"| {c['title']} | {ICONS.get(c['status'], '')} {c['status']} "
            f"| {fmt(c['demand'], c['unit'])} "
            f"| {fmt(c['capacity'], c['unit'])} | {use} "
            f"| {c['combination'] or '—'} | {c['reason']} |")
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
    lines += [f"- {c['id']} ({c['level']}): " +
              ", ".join(f"{k}×{v:g}" for k, v in c["factors"].items())
              for c in r["combinationsUsed"]]
    lines += ["", "## Notes / limits"]
    lines += [f"- {n}" for n in r["notes"]]
    lines += ["",
              "_Preliminary review aid. Unsupported or missing required input "
              "never produces PASS. Final design remains with the responsible "
              "engineer._", ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="industrial-review-agent")
    ap.add_argument("project", nargs="?",
                    help="footing project JSON (Footing Design Pro schema)")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    ap.add_argument("--summary", action="store_true",
                    help="print only the one-line verdict")
    ap.add_argument("--demo", action="store_true",
                    help="run both bundled examples (regression + warehouse wind)")
    ap.add_argument("-o", "--output", help="also write the Markdown report here")
    args = ap.parse_args(argv)

    if args.demo:
        root = Path(__file__).resolve().parent.parent / "examples"
        ok = True
        for name in ("regression.json", "warehouse-wind.json"):
            raw = json.loads((root / name).read_text(encoding="utf-8"))
            result, gaps = design(raw)
            print(f"{raw.get('name', name)}")
            print("  " + verdict_line(result, gaps).replace("**", ""))
            ok = ok and result.overall == "PASS"
        return 0 if ok else 1
    if not args.project:
        ap.error("give a project JSON file, or use --demo")
    try:
        raw = json.loads(Path(args.project).read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"error: file not found: {args.project}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"error: invalid JSON in {args.project}: {e}", file=sys.stderr)
        return 2
    result, gaps = design(raw)
    if args.json:
        payload = result.as_dict()
        payload["inputGaps"] = gaps
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif args.summary:
        print(verdict_line(result, gaps).replace("**", ""))
    else:
        report = render(raw.get("name", "Untitled footing"), result, gaps)
        print(report)
        if args.output:
            Path(args.output).write_text(report, encoding="utf-8")
    return 0 if result.overall == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
