# Industrial Review Agent — وكيل مراجعة المشاريع الصناعية

An agent that reviews industrial-project foundation data the way a
consulting engineer would: it lists what is missing or ambiguous, checks an
isolated reinforced-concrete footing with a documented calculation engine,
and returns a one-page **PASS / FAIL / NOT VERIFIED** report with demand,
capacity, governing load combination, reasons and assumptions.

Built by Eng. Omar Kamel (industrial factories & projects consultant) for
the Archil Holiday Hackathon and Merry Shipmas, December 2026. One project,
two submissions: v0.1 here first, then developed further.

> Status: **v0.3 — independent validation pack applied (2026-12-12).**
> Archil submission complete (2026-12-11), live run verified, demo video:
> https://youtu.be/shff-U0YcTk · X entry:
> https://x.com/amros4567/status/2131545836127473709
> Next: Merry Shipmas development (Dec 12–20).
>
> **Validation (2026-12-12):** the owner's independent hand-calculation
> pack (RC-01…03, ST-00…05, EXT-01) was run on the current engine first,
> the baseline recorded as-is, then the engine fixed to match hand
> calculations within the pack tolerances (118 checks, 0 failures):
> partial-contact (uniaxial and biaxial) pressure solved with equilibrium,
> uplift never converted to bearing via `abs()`, moment transfer
> `Mbase = M + r × F`, missing input ≠ zero, MANUAL size never silently
> changed. Full before/after table: [docs/VALIDATION.md](docs/VALIDATION.md).
> Matching hand calculations is **not** a design approval or a claim of
> SBC/ACI compliance for construction.
>
> **Update (2026-12-12, desktop 1.2.0 / mobile 2.2.0):** calculation
> runs only when **Calculate** is pressed (top bar: “parameters changed —
> press Calculate”), so typing never freezes; and dimensions are
> auto-corrected with the **minimum increase** until a full **PASS**,
> showing from/to size and the blocking check. Screenshot case qa=100:
> 3450×2650×600 PASS; manual 3300×2800 corrected by +50 mm only.
> Details: [docs/FOOTING-FIXES-2026-12-12.md](docs/FOOTING-FIXES-2026-12-12.md).
>
> Footing Design Pro (the engine's home) was rebuilt with a dark
> full-screen Arabic/English UI for desktop and mobile — project/code →
> materials/soil → dimensions → loads → results/checks → PDF report,
> SBC/ACI switch, JSON save/open. The owner describes it as the first of
> its kind for steel-structure footing loads (owner's claim, not
> independently verified).

## Why

Most AI demos guess. Engineering review must not: unsupported or missing
required input **never produces PASS** here. Ambiguous load cases
(seismic / wind / temperature) are flagged `NOT_VERIFIED` until the engineer
supplies explicit combinations — the agent never blindly sums all 14 cases.

## Quick start

No dependencies beyond Python 3.10+.

```bash
python3 -m industrial_review_agent --demo            # both examples, verdict lines
python3 -m industrial_review_agent examples/regression.json
python3 -m industrial_review_agent examples/warehouse-wind.json --summary
python3 -m industrial_review_agent examples/regression.json --json
python3 -m industrial_review_agent examples/regression.json -o reports/out.md
python3 -m unittest discover -s tests -v            # 13 tests
```

Exit code is `0` only when the overall result is `PASS`.

## Input

One JSON file per footing, same schema as the Footing Design Pro Android
app: the 14 preserved base load cases (`SEIS_L, SEIS_R, DL, LR, CL, WL1,
WL2, WR1, WR2, WE1, WE2, T1, T2, LL`), forces in kN and moments in kN·m at
the top of footing, positive `Fy` = downward compression. Geometry, soil
(`qa`, gross/net basis, founding depth, unit weights, friction), materials
(`f'c`, `fy`), `AUTO` bounded sizing or `MANUAL` fixed dimensions, and
optional explicit SLS/ULS combinations. Missing fields fall back to
documented defaults **and are reported as input gaps** — never silently.

## Checks

Load-combination coverage · soil bearing with eccentricity and uniaxial
partial contact · uplift/contact · sliding · overturning · one-way shear
both directions · punching incl. unbalanced-moment transfer · flexure and
bottom reinforcement both directions · development/anchorage · top-steel
indication. Biaxial partial contact, torsion `My`, and hogging top-mat
design are explicitly `NOT_VERIFIED`, not invented.

## Engine provenance

`industrial_review_agent/engine_port.py` is a faithful Python port of the
interface and documented formulas of Footing Design Pro's pure-Kotlin
engine (`Engine.kt` / `Model.kt`), validated by the owner against manual
calculations. Code basis: ACI 318-19 provisions cited per check, ASCE 7-16
style load factors. **SBC edition/compliance is not claimed** — the
responsible engineer confirms it. Excel/Robot reference comparison remains
`NOT_VERIFIED` until source files are supplied and aligned.

Documented example: [examples/EXAMPLE.md](examples/EXAMPLE.md) ·
sample output: [reports/regression-report.md](reports/regression-report.md)

## How it uses Archil

Project data and generated reports live on an **Archil disk**, and the
check runs **on Archil** via serverless exec (microVM, disk mounted at
`/mnt/archil`), so reviews persist between calls and can be shared
across a team. `archil_run.py` is the integration:
`python3 archil_run.py --dry-run` prints the exact plan with no API
calls; a live run needs your own `ARCHIL_API_KEY`/`ARCHIL_REGION`.

**Live run verified 2026-12-11:** disk `industrial-review-agent`
created in `aws-us-east-1`, 5 payload files uploaded, exec exit code 0,
both examples PASS on Archil at that time (regression AUTO 2250×2650×500 mm,
qmax 165.29/170 kPa; warehouse wind MANUAL 2600×2600×600 mm,
bearing 135.70/200 kPa), reports persisted on the disk. Note: after the
2026-12-12 validation fixes (correct moment sign), the same warehouse
input now gives qmax 145.83 kPa and NOT_VERIFIED (top steel) instead of
PASS; regression is unchanged at 165.29 kPa PASS.
Evidence: [docs/ARCHIL_RUN.md](docs/ARCHIL_RUN.md) ·
details: [docs/ARCHIL.md](docs/ARCHIL.md).

## Roadmap to submission

- [x] v0.2: input gaps + footing checks + one-page report, two examples
      (regression AUTO; warehouse wind MANUAL with sliding/overturning)
- [x] Archil integration prepared (`archil_run.py`, dry-run verified)
- [x] Live run on Archil (2026-12-11): disk created in aws-us-east-1,
      5 files uploaded, exec exit 0, both examples PASS, reports on disk
      — evidence in [docs/ARCHIL_RUN.md](docs/ARCHIL_RUN.md)
- [x] Public GitHub repository:
      https://github.com/alkamael1988-cell/industrial-review-agent
- [x] YouTube demo video (unlisted): https://youtu.be/shff-U0YcTk —
      script: [docs/VIDEO_SCRIPT.md](docs/VIDEO_SCRIPT.md)
- [x] X post linking repo + video (@archildata, #ArchilHolidayHack):
      https://x.com/amros4567/status/2131545836127473709
- [x] Full checklist: [docs/SUBMISSION_CHECKLIST.md](docs/SUBMISSION_CHECKLIST.md)
- [ ] Merry Shipmas: read project files, extract gaps/conflicts, launch page

## Limits

Preliminary review aid only. Final design remains with the responsible
engineer.

## Related project by the author

**Matcher Pro TV** — an Android TV / Google TV launcher by Eng. Omar Kamel,
published for everyone to benefit from:
https://github.com/alkamael1988-cell/matcher-pro-tv

**Mizan Health** — connects any Google Health / Health Connect device and
presents your health beautifully, by Eng. Omar Kamel:
https://github.com/alkamael1988-cell/mizan-health
