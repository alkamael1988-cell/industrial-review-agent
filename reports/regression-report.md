# 🏗️ Industrial Review Agent — footing check: Regression example (comparison only)

✅ **PASS** · 2250×2650×500 mm · ➖ 3 NA · ✅ 10 PASS · no input gaps

## Input gaps / assumptions forced by missing data
- none

## Checks

| Check | Status | Demand | Capacity | Use | Combination | Reason |
|---|---|---|---|---|---|---|
| Load combination coverage | ✅ PASS | — | — | — | — | All non-zero cases covered by explicit combinations. |
| Soil bearing (GROSS) | ✅ PASS | 165.29 kPa | 170.00 kPa | 97% | SLS1 D+L | Gross pressure incl. footing + backfill weight. |
| Uplift / contact | ✅ PASS | 80.03 kPa | 0.00 kPa | — | — | Full contact, qmin ≥ 0. |
| Sliding | ➖ NA | — | — | — | — | Zero horizontal demand in all SLS combinations. |
| Overturning | ➖ NA | — | — | — | — | No eccentricity in SLS combinations. |
| One-way shear X | ✅ PASS | 211.13 kN | 771.71 kN | 27% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 §22.5, φVc=0.75·0.17λ√f'c·b·d, section at d from face. |
| One-way shear Z | ✅ PASS | 280.36 kN | 630.08 kN | 44% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 §22.5, φVc=0.75·0.17λ√f'c·b·d, section at d from face. |
| Punching shear (incl. unbalanced moment) | ✅ PASS | 0.58 MPa | 1.36 MPa | 43% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 §22.6; bo=4236 mm, αs=40 interior assumed, γv=0.40, J approximated. |
| Flexure X (bottom) | ✅ PASS | 176.40 kN·m | — | — | ULS2 1.2D+1.6L+0.5Lr | As,req=2385 mm², provided 22Ø12 (2488 mm²) @ 118 mm. Minimum steel governs. |
| Development/anchorage X | ✅ PASS | 326.64 mm | 725.00 mm | 45% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 §25.4 simplified ld (ψt=ψe=1, Ktr=0, (cb)/db capped 2.5); available = cantilever − cover. |
| Flexure Z (bottom) | ✅ PASS | 234.02 kN·m | — | — | ULS2 1.2D+1.6L+0.5Lr | As,req=2025 mm², provided 18Ø12 (2036 mm²) @ 123 mm. Minimum steel governs. |
| Development/anchorage Z | ✅ PASS | 326.64 mm | 925.00 mm | 35% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 §25.4 simplified ld (ψt=ψe=1, Ktr=0, (cb)/db capped 2.5); available = cantilever − cover. |
| Top reinforcement | ➖ NA | — | — | — | — | No hogging demand indicated under governing combinations; minimum bottom steel governs. |

## Reinforcement (bottom)
- X: 22Ø12 @ 118 mm — As,req 2385 mm², provided 2488 mm² (PASS). Minimum steel governs.
- Z: 18Ø12 @ 123 mm — As,req 2025 mm², provided 2036 mm² (PASS). Minimum steel governs.

## AUTO trials (61 recorded, 1 accepted)
- 1750×2050×500 mm, qmax=260.81 kPa, rejected: Soil bearing (GROSS): Gross pressure incl. footing + backfill weight.
- 2050×1750×500 mm, qmax=260.81 kPa, rejected: Soil bearing (GROSS): Gross pressure incl. footing + backfill weight.
- 2250×2650×500 mm, qmax=165.29 kPa, ACCEPTED

## Combinations used
- SLS1 D+L (SLS): DL×1, CL×1, LL×1
- SLS2 D+Lr (SLS): DL×1, CL×1, LR×1
- SLS3 D only (min) (SLS): DL×1, CL×1
- ULS1 1.4D (ULS): DL×1.4, CL×1.4
- ULS2 1.2D+1.6L+0.5Lr (ULS): DL×1.2, CL×1.2, LL×1.6, LR×0.5
- ULS3 1.2D+1.6Lr+0.5L (ULS): DL×1.2, CL×1.2, LR×1.6, LL×0.5
- ULS4 0.9D (uplift) (ULS): DL×0.9, CL×0.9

## Notes / limits
- Code basis: ACI 318-19 / ASCE 7-16 load factors (review; SBC edition to be confirmed by engineer). SBC edition/compliance NOT claimed — confirm with responsible engineer.
- Reference-file comparison (Excel/Robot) NOT VERIFIED unless source files are supplied and aligned.
- AUTO: bounded trials (100 mm plan steps, 50 mm thickness steps); NOT VERIFIED items never counted as PASS and did not trigger enlargement.

_Preliminary review aid. Unsupported or missing required input never produces PASS. Final design remains with the responsible engineer._
