# Documented example — regression footing

Input: [regression.json](regression.json) (same file as Footing Design Pro's
`examples/regression-project.json`). Output:
[../reports/regression-report.md](../reports/regression-report.md).

## Hand check

Service gravity sum, excluding footing/backfill weight:

```
DL + CL + LL = 325.133 + 30.641 + 508.356 = 864.130 kN
```

`qa = 170 kPa` (gross), `f'c = 30 MPa`, `fy = 410 MPa`, pedestal
650×650 mm, thickness 500 mm, founding depth 1000 mm,
γsoil = 18 kN/m³, γconcrete = 24 kN/m³. CL is confirmed dead-type in this
example (`clConfirmedDeadType: true`); without that confirmation the agent
reports combination coverage `NOT_VERIFIED`.

## Actual run (2026-12-11, local)

```
$ python3 -m industrial_review_agent examples/regression.json
Overall: PASS
Footing: B×L×h = 2250 × 2650 × 500 mm
Soil bearing (GROSS): PASS — demand 165.29 kPa / capacity 170.00 kPa (SLS1 D+L)
Sliding / Overturning: NA (zero horizontal demand / no eccentricity)
One-way shear, punching, flexure, anchorage: PASS (ULS2 1.2D+1.6L+0.5Lr)
```

This matches the Kotlin Footing Design Pro engine on the same input
(AUTO 2250×2650×500 mm, qmax ≈ 165.3 kPa), which the owner had already
found close to his manual calculations. Earlier comparison observations —
Excel AUTO 2550×2550 mm (qmax ≈ 168.04 kPa) and Robot 3230×3230 mm — are
**not** expected outputs: their assumptions are unknown, constants were
not tuned to match them, and the comparison stays `NOT_VERIFIED` until the
source files are supplied and aligned (code editions, axes, reaction
plane, net/gross basis, weights, cover/rebar).

## Second example — warehouse wind (synthetic)

`warehouse-wind.json`: MANUAL 2600×2600×600 mm, DL 420 + LL 260 kN,
WL1 Fx=55 kN, Fy=−40 kN (uplift), Mz=180 kN·m, with explicit SLS/ULS
wind combinations supplied by the engineer. Actual run (2026-12-11):

```
✅ PASS · 2600×2600×600 mm · ➖ 1 NA · ✅ 12 PASS · no input gaps
Soil bearing qmax 135.70/200 kPa · Sliding FS 7.69 · Overturning FS 8.31
```

MANUAL dimensions are kept exactly; remove the explicit combinations
and the same wind case flips coverage to ⚠️ NOT_VERIFIED — the agent
never assumes wind concurrency on its own. Full output:
[../reports/warehouse-wind-report.md](../reports/warehouse-wind-report.md).
