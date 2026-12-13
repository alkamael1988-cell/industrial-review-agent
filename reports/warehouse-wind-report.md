# 🏗️ Industrial Review Agent — footing check: Warehouse column footing with wind (synthetic demo)

⚠️ **Overall: NOT_VERIFIED (2 checks not performed)** · computed: 12 PASS / 1 NOT_VERIFIED · 2600×2600×600 mm  _(preliminary)_

## Input gaps / assumptions forced by missing data
- none for computed checks
- settlement: no soil profile / compressibility / settlement limit
- groundwater: no groundwater table depth

## Checks

| Check | Status | Demand | Capacity | Use | Combination | Reason |
|---|---|---|---|---|---|---|
| Load combination coverage | ✅ PASS | — | — | — | — | All non-zero cases covered at both SLS and ULS levels. |
| Soil bearing (GROSS) | ✅ PASS | 145.83 kPa | 200.00 kPa | 73% | SLS3 D+0.75L+0.45W | Gross pressure incl. weights per combination settings. |
| Uplift / contact | ✅ PASS | 39.75 kPa | ≥ 0 kPa | — | — | Full contact, qmin ≥ 0. |
| Sliding | ✅ PASS | 7.69 FS | 1.50 FS | 20% | SLS2 D+0.6W | FS = R/H = μ·N/H, μ=0.45 (passive pressure / shear key ignored; N≤0 gives FS=0). |
| Overturning | ✅ PASS | 5.73 FS | 1.50 FS | 26% | SLS2 D+0.6W | FS = edge distance along the biaxial resultant eccentricity direction / |e| (uniaxial case reduces to (D/2)/|e|). |
| One-way shear X | ✅ PASS | 228.53 kN | 376.46 kN | 61% | ULS2 1.2D+1.0W+L | ACI 318-19 Table 22.5.5.1(c), no shear reinforcement: φVc=0.75·0.66·λs·λ·ρw^(1/3)·√f'c·bw·d, λs=0.807 (22.5.5.1.3; 13.2.6.2 permits neglecting it for shallow foundations — applied conservatively), ρw=0.00209 from final 14Ø16, section at d=517 mm from face; demand enveloped over ULS combinations, compression-only pressure. |
| One-way shear Z | ✅ PASS | 194.26 kN | 372.56 kN | 52% | ULS1 1.2D+1.6L | ACI 318-19 Table 22.5.5.1(c), no shear reinforcement: φVc=0.75·0.66·λs·λ·ρw^(1/3)·√f'c·bw·d, λs=0.816 (22.5.5.1.3; 13.2.6.2 permits neglecting it for shallow foundations — applied conservatively), ρw=0.00216 from final 14Ø16, section at d=501 mm from face; demand enveloped over ULS combinations, compression-only pressure. |
| Punching shear (incl. unbalanced moment) | ✅ PASS | 0.41 MPa | 1.10 MPa | 38% | ULS2 1.2D+1.0W+L | ACI 318-19 Table 22.6.5.2 with λs=0.812 (22.5.5.1.3; 13.2.6.2 permits neglecting it for two-way isolated footings — applied conservatively); bo=4036 mm, d=509 mm (mean of final-bar depths 517/501), Vu=615.0 kN, αs=40 interior assumed. |
| Flexure X (bottom) | ✅ PASS | 229.66 kN·m | 540.61 kN·m | 42% | ULS2 1.2D+1.0W+L | Mu enveloped over ULS combinations at pedestal face, d=517 mm from final Ø16 bars on 75 mm cover. As,req=2808 mm², provided 14Ø16 (2815 mm²) @ 187 mm. Minimum steel governs. |
| Development/anchorage X | ✅ PASS | 356.92 mm | 975.00 mm | 37% | ULS2 1.2D+1.0W+L | ACI 318-19 §25.4.2 simplified ld (ψt=ψe=1, ψs=0.8 for db=16 mm (≤ 19 mm), cb=83 mm = min(cover+db/2, spacing/2) per §25.4.2.3, Ktr=0, (cb+Ktr)/db capped 2.5, ld ≥ 300 mm); available = cantilever − cover. |
| Flexure Z (bottom) | ✅ PASS | 195.06 kN·m | 523.59 kN·m | 37% | ULS1 1.2D+1.6L | Mu enveloped over ULS combinations at pedestal face, d=501 mm from final Ø16 bars on 75 mm cover. As,req=2808 mm², provided 14Ø16 (2815 mm²) @ 187 mm. Minimum steel governs. |
| Development/anchorage Z | ✅ PASS | 356.92 mm | 975.00 mm | 37% | ULS1 1.2D+1.6L | ACI 318-19 §25.4.2 simplified ld (ψt=ψe=1, ψs=0.8 for db=16 mm (≤ 19 mm), cb=83 mm = min(cover+db/2, spacing/2) per §25.4.2.3, Ktr=0, (cb+Ktr)/db capped 2.5, ld ≥ 300 mm); available = cantilever − cover. |
| Top reinforcement | ⚠️ NOT_VERIFIED | — | — | — | — | Hogging/uplift-type demand indicated; top mat design not verified by this engine version. |
| Settlement | ⚠️ NOT_VERIFIED | — | — | — | — | Not performed: no soil profile/compressibility data or settlement limit supplied to this engine; a bearing-pressure PASS does not verify settlement. Supply the data, or set settlementVerifiedByEngineer=true with settlementVerificationRef citing the external check. |
| Groundwater | ⚠️ NOT_VERIFIED | — | — | — | — | Not performed: no groundwater/table depth supplied; buoyancy/uplift and effective-stress effects are not verified. Supply the data, or set groundwaterVerifiedByEngineer=true with groundwaterVerificationRef citing the external check. |

## Checks not performed by this engine
- ⚠️ Settlement: NOT VERIFIED — Not performed: no soil profile/compressibility data or settlement limit supplied to this engine; a bearing-pressure PASS does not verify settlement. Supply the data, or set settlementVerifiedByEngineer=true with settlementVerificationRef citing the external check.
- ⚠️ Groundwater: NOT VERIFIED — Not performed: no groundwater/table depth supplied; buoyancy/uplift and effective-stress effects are not verified. Supply the data, or set groundwaterVerifiedByEngineer=true with groundwaterVerificationRef citing the external check.
- The computed-checks verdict above does not cover these; Overall cannot be PASS until they are closed.

## High-utilization warnings (≥ 90%)
- none

## Reinforcement (bottom)
- X: 14Ø16 @ 187 mm — As,req 2808 mm², provided 2815 mm² (PASS). Minimum steel governs.
- Z: 14Ø16 @ 187 mm — As,req 2808 mm², provided 2815 mm² (PASS). Minimum steel governs.

## Combinations used
- SLS1 D+L (SLS): DL×1.0, LL×1.0
- SLS2 D+0.6W (SLS): DL×1.0, WL1×0.6
- SLS3 D+0.75L+0.45W (SLS): DL×1.0, LL×0.75, WL1×0.45
- ULS1 1.2D+1.6L (ULS): DL×1.2, LL×1.6
- ULS2 1.2D+1.0W+L (ULS): DL×1.2, LL×1.0, WL1×1.0
- ULS3 0.9D+1.0W (ULS): DL×0.9, WL1×1.0

## Notes / limits
- ULS net pressure excludes uniform footing self-weight (cancels once); factored backfill pressure on the footing is not separately verified.
- Overall PASS requires every check, including settlement and groundwater; a computed-checks PASS alone is not a complete verification.
- barDiaXMm/barDiaZMm are the footing BOTTOM (mat) bar diameters in X/Z (not pedestal bars); the engine provides exactly those diameters or fails explicitly — it never substitutes another diameter.
- Axes: X/Z in plan, Y down, Fy positive compression; q=N/A+Mz·x/Iz−Mx·z/Ix; Mbase=M+r×F.
- Code basis: ACI 318-19 / ASCE 7-16 load factors (review; SBC edition to be confirmed by engineer). SBC edition/compliance NOT claimed — confirm with responsible engineer.
- Reference-file comparison (Excel/Robot) NOT VERIFIED unless source files are supplied and aligned.

_Preliminary review aid. Unsupported or missing required input never produces PASS. Final design remains with the responsible engineer._
