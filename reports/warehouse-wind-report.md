# 🏗️ Industrial Review Agent — footing check: Warehouse column footing with wind (synthetic demo)

✅ **PASS** · 2600×2600×600 mm · ➖ 1 NA · ✅ 12 PASS · no input gaps

## Input gaps / assumptions forced by missing data
- none

## Checks

| Check | Status | Demand | Capacity | Use | Combination | Reason |
|---|---|---|---|---|---|---|
| Load combination coverage | ✅ PASS | — | — | — | — | All non-zero cases covered by explicit combinations. |
| Soil bearing (GROSS) | ✅ PASS | 135.70 kPa | 200.00 kPa | 68% | SLS3 D+0.75L+0.45W | Gross pressure incl. footing + backfill weight. |
| Uplift / contact | ✅ PASS | 53.27 kPa | 0.00 kPa | — | — | Full contact, qmin ≥ 0. |
| Sliding | ✅ PASS | 7.69 FS | 1.50 FS | 20% | SLS2 D+0.6W | FS = μ·P/H, μ=0.45 (passive pressure ignored). |
| Overturning | ✅ PASS | 8.31 FS | 1.50 FS | 18% | SLS2 D+0.6W | FS = (D/2)/|e| resultant method. |
| One-way shear X | ✅ PASS | 188.60 kN | 938.72 kN | 20% | ULS1 1.2D+1.6L | ACI 318-19 §22.5, φVc=0.75·0.17λ√f'c·b·d, section at d from face. |
| One-way shear Z | ✅ PASS | 194.26 kN | 909.67 kN | 21% | ULS1 1.2D+1.6L | ACI 318-19 §22.5, φVc=0.75·0.17λ√f'c·b·d, section at d from face. |
| Punching shear (incl. unbalanced moment) | ✅ PASS | 0.38 MPa | 1.36 MPa | 28% | ULS1 1.2D+1.6L | ACI 318-19 §22.6; bo=4036 mm, αs=40 interior assumed, γv=0.40, J approximated. |
| Flexure X (bottom) | ✅ PASS | 195.06 kN·m | — | — | ULS1 1.2D+1.6L | As,req=2808 mm², provided 25Ø12 (2827 mm²) @ 102 mm. Minimum steel governs. |
| Development/anchorage X | ✅ PASS | 334.61 mm | 975.00 mm | 34% | ULS1 1.2D+1.6L | ACI 318-19 §25.4 simplified ld (ψt=ψe=1, Ktr=0, (cb)/db capped 2.5); available = cantilever − cover. |
| Flexure Z (bottom) | ✅ PASS | 195.06 kN·m | — | — | ULS1 1.2D+1.6L | As,req=2808 mm², provided 25Ø12 (2827 mm²) @ 102 mm. Minimum steel governs. |
| Development/anchorage Z | ✅ PASS | 334.61 mm | 975.00 mm | 34% | ULS1 1.2D+1.6L | ACI 318-19 §25.4 simplified ld (ψt=ψe=1, Ktr=0, (cb)/db capped 2.5); available = cantilever − cover. |
| Top reinforcement | ➖ NA | — | — | — | — | No hogging demand indicated under governing combinations; minimum bottom steel governs. |

## Reinforcement (bottom)
- X: 25Ø12 @ 102 mm — As,req 2808 mm², provided 2827 mm² (PASS). Minimum steel governs.
- Z: 25Ø12 @ 102 mm — As,req 2808 mm², provided 2827 mm² (PASS). Minimum steel governs.

## Combinations used
- SLS1 D+L (SLS): DL×1, LL×1
- SLS2 D+0.6W (SLS): DL×1, WL1×0.6
- SLS3 D+0.75L+0.45W (SLS): DL×1, LL×0.75, WL1×0.45
- ULS1 1.2D+1.6L (ULS): DL×1.2, LL×1.6
- ULS2 1.2D+1.0W+L (ULS): DL×1.2, LL×1, WL1×1
- ULS3 0.9D+1.0W (ULS): DL×0.9, WL1×1

## Notes / limits
- Code basis: ACI 318-19 / ASCE 7-16 load factors (review; SBC edition to be confirmed by engineer). SBC edition/compliance NOT claimed — confirm with responsible engineer.
- Reference-file comparison (Excel/Robot) NOT VERIFIED unless source files are supplied and aligned.

_Preliminary review aid. Unsupported or missing required input never produces PASS. Final design remains with the responsible engineer._
