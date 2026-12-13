Live demo: https://alkamael1988-cell.github.io/industrial-review-agent/

# Industrial Review Agent — وكيل مراجعة المشاريع الصناعية

An agent that reviews industrial-project foundation data the way a
consulting engineer would: it lists what is missing or ambiguous, checks an
isolated reinforced-concrete footing with a documented calculation engine,
and returns a one-page **PASS / FAIL / NOT VERIFIED** report with demand,
capacity, governing load combination, reasons and assumptions.

Built by Eng. Omar Kamel (industrial factories & projects consultant) for
the Archil Holiday Hackathon and Merry Shipmas, December 2026. One project,
two submissions: v0.1 here first, then developed further.

> Status: **v2 — project-file review built for Merry Shipmas (2026-12-12)**
> (v0.3 validation pack applied earlier the same day).
> Archil submission complete (2026-12-11), live run verified, demo video:
> https://youtu.be/shff-U0YcTk · X entry:
> https://x.com/amros4567/status/2131438183162192263
> Next: Merry Shipmas development (Dec 12–20).
>
> **Validation (2026-12-12):** the owner's independent hand-calculation
> pack (RC-01…03, ST-00…05, EXT-01) was run on the current engine first,
> the baseline recorded as-is, then the engine fixed to match hand
> calculations within the pack tolerances (original run 118 checks;
the included runner was re-run on 2026-12-12 and gives 119 assertions,
0 failures — evidence in `validation-evidence/`, rerun with
`cd validation-evidence && node test-validation.js`):
> partial-contact (uniaxial and biaxial) pressure solved with equilibrium,
> uplift never converted to bearing via `abs()`, moment transfer
> `Mbase = M + r × F`, missing input ≠ zero, MANUAL size never silently
> changed. Full before/after table: [docs/VALIDATION.md](docs/VALIDATION.md).
> Matching hand calculations is **not** a design approval or a claim of
> SBC/ACI compliance for construction.
>
> **Update (2026-12-12 late, Footing Design Pro desktop 1.3.0 / mobile 2.3.1):**
> the overall verdict is now **NOT VERIFIED** whenever settlement and
> groundwater have not been verified (engineer attestation + reference
> required to close them); PASS applies to the computed checks only,
> shown separately. In **MANUAL** mode the entered dimensions are fixed —
> Calculate never rewrites them; any corrected size is a separate,
> unapplied suggestion (auto-correction stays in AUTO only). Verified:
> verdict/MANUAL tests 28/28, validation 119/119, Python agent tests 107/107,
> preset-card numbers verified against the engine 26/26 (mobile 2.3.1).
> Both apps ship in this package in `validation-evidence/`
> (`footing-design-pro-desktop.html`, `footing-design-pro-mobile.html`)
> together with their verification evidence.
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

No dependencies beyond Python 3.10+ to run the agent. **Node.js is
required for the full test suite**: the web-checker tests and the
Python/JS parity test (`tests/test_parity.py`, all 20 validation
cases + MANUAL examples through both engines) skip without it, so a
green run without Node does not verify parity.

```bash
python3 -m industrial_review_agent --demo            # both examples, verdict lines
python3 -m industrial_review_agent examples/regression.json
python3 -m industrial_review_agent examples/warehouse-wind.json --summary
python3 -m industrial_review_agent examples/regression.json --json
python3 -m industrial_review_agent examples/regression.json -o reports/out.md
python3 -m industrial_review_agent examples/project-sample/loads.csv \
    examples/project-sample/spec.txt examples/project-sample/geotech.pdf
python3 -m unittest discover -s tests -v            # 107 tests (Node required, see above)
```

Exit code is `0` only when the overall result is `PASS`. Settlement and
groundwater are **not computed** by this engine: without data they are
reported `NOT_VERIFIED` (not performed) and block an Overall PASS — the
report always shows the computed-checks verdict separately (sample:
⚠️ NOT VERIFIED — computed checks PASS, Settlement/Groundwater not
performed). This is deliberate: Overall cannot be PASS while
settlement/groundwater are unverified. They close only via an
engineer attestation with a reference (`settlementVerifiedByEngineer` /
`groundwaterVerifiedByEngineer` = true plus `settlementVerificationRef` /
`groundwaterVerificationRef` citing the external check).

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
bottom reinforcement both directions · development/anchorage (ACI 318-19
§25.4.2 simplified ld incl. ψs=0.8 for db ≤ 19 mm) · top-steel
indication · settlement and groundwater listed as NOT VERIFIED (not
performed) unless externally verified and attested with a reference. Biaxial partial contact, torsion `My`, and hogging top-mat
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
PASS; regression computed checks still PASS at 165.29 kPa, but since the
2026-12-12 owner review its Overall is NOT_VERIFIED until settlement and
groundwater are attested externally (see above).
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
      https://x.com/amros4567/status/2131438183162192263
- [x] Full checklist: [docs/SUBMISSION_CHECKLIST.md](docs/SUBMISSION_CHECKLIST.md)
- [x] Merry Shipmas v2: read real project files (PDF/TXT/CSV/JSON),
      extract gaps/contradictions with provenance, FAIL + NOT_VERIFIED
      examples, launch page — [docs/V2.md](docs/V2.md)

## Developer tools

**OpenCode providers** — connect an AI provider account and select a model
for development work on this repository:
https://opencode.ai/docs/providers/

In OpenCode, run `/connect`, choose a provider and enter its credentials,
then run `/models` to select a model. Provider credentials stay with the
developer and are never committed to this repository.

## External review fixes (2026-12-14)

UTF-8 stdout/stderr (no crash on a Windows cp1252 console);
non-numeric JSON values such as `{"bMm": "abc"}` return
NOT_VERIFIED instead of crashing; Python/JS parity test over all
20 validation cases; `cb = min(cover + db/2, spacing/2)`
(ACI 318-19 §25.4.2.3); minimum steel
`rho_min = max(0.0014, 0.0018*420/fy)` (§24.4.3.2); overturning FS
along the biaxial resultant eccentricity direction; web quick-check
wording states its limited field scope. The included CI workflow
(`.github/workflows/tests.yml`, added via the GitHub UI or a PAT with
workflow scope) runs Ubuntu + Windows on Python 3.10-3.13, including
the JS validation/verdict/preset packs and a cp1252 console check.
MIT licensed
(see `LICENSE`).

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
