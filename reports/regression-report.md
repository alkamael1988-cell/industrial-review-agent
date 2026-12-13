# 🏗️ Industrial Review Agent — footing check: Regression example (comparison only)

⚠️ **Overall: NOT_VERIFIED (2 checks not performed)** · computed: 10 PASS / 3 NA · 2250×2650×500 mm  _(preliminary)_

## Input gaps / assumptions forced by missing data
- none for computed checks
- settlement: no soil profile / compressibility / settlement limit
- groundwater: no groundwater table depth

## Checks

| Check | Status | Demand | Capacity | Use | Combination | Reason |
|---|---|---|---|---|---|---|
| Load combination coverage | ✅ PASS | — | — | — | — | All non-zero cases covered at both SLS and ULS levels. |
| Soil bearing (GROSS) | ✅ PASS | 165.29 kPa | 170.00 kPa | 97% | SLS1 D+L | Gross pressure incl. weights per combination settings. |
| Uplift / contact | ✅ PASS | 80.03 kPa | ≥ 0 kPa | — | — | Full contact, qmin ≥ 0. |
| Sliding | ➖ NA | — | — | — | — | Zero horizontal demand in all evaluated SLS combinations. |
| Overturning | ➖ NA | — | — | — | — | No eccentricity in evaluated SLS combinations. |
| One-way shear X | ✅ PASS | 211.13 kN | 345.62 kN | 61% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 Table 22.5.5.1(c), no shear reinforcement: φVc=0.75·0.66·λs·λ·ρw^(1/3)·√f'c·bw·d, λs=0.866 (22.5.5.1.3; 13.2.6.2 permits neglecting it for shallow foundations — applied conservatively), ρw=0.00237 from final 13Ø16, section at d=417 mm from face; demand enveloped over ULS combinations, compression-only pressure. |
| One-way shear Z | ✅ PASS | 280.36 kN | 289.06 kN | 97% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 Table 22.5.5.1(c), no shear reinforcement: φVc=0.75·0.66·λs·λ·ρw^(1/3)·√f'c·bw·d, λs=0.876 (22.5.5.1.3; 13.2.6.2 permits neglecting it for shallow foundations — applied conservatively), ρw=0.00245 from final 11Ø16, section at d=401 mm from face; demand enveloped over ULS combinations, compression-only pressure. |
| Punching shear (incl. unbalanced moment) | ✅ PASS | 0.58 MPa | 1.18 MPa | 49% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 Table 22.6.5.2 with λs=0.871 (22.5.5.1.3; 13.2.6.2 permits neglecting it for two-way isolated footings — applied conservatively); bo=4236 mm, d=409 mm (mean of final-bar depths 417/401), Vu=1007.0 kN, αs=40 interior assumed. |
| Flexure X (bottom) | ✅ PASS | 176.40 kN·m | 394.55 kN·m | 45% | ULS2 1.2D+1.6L+0.5Lr | Mu enveloped over ULS combinations at pedestal face, d=417 mm from final Ø16 bars on 75 mm cover. As,req=2443 mm², provided 13Ø16 (2614 mm²) @ 207 mm. Minimum steel governs. |
| Development/anchorage X | ✅ PASS | 348.42 mm | 725.00 mm | 48% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 §25.4.2 simplified ld (ψt=ψe=1, ψs=0.8 for db=16 mm (≤ 19 mm), cb=83 mm = min(cover+db/2, spacing/2) per §25.4.2.3, Ktr=0, (cb+Ktr)/db capped 2.5, ld ≥ 300 mm); available = cantilever − cover. |
| Flexure Z (bottom) | ✅ PASS | 234.02 kN·m | 320.81 kN·m | 73% | ULS2 1.2D+1.6L+0.5Lr | Mu enveloped over ULS combinations at pedestal face, d=401 mm from final Ø16 bars on 75 mm cover. As,req=2074 mm², provided 11Ø16 (2212 mm²) @ 208 mm. Minimum steel governs. |
| Development/anchorage Z | ✅ PASS | 348.42 mm | 925.00 mm | 38% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 §25.4.2 simplified ld (ψt=ψe=1, ψs=0.8 for db=16 mm (≤ 19 mm), cb=83 mm = min(cover+db/2, spacing/2) per §25.4.2.3, Ktr=0, (cb+Ktr)/db capped 2.5, ld ≥ 300 mm); available = cantilever − cover. |
| Top reinforcement | ➖ NA | — | — | — | — | No hogging demand indicated under governing combinations; minimum bottom steel governs. |
| Settlement | ⚠️ NOT_VERIFIED | — | — | — | — | Not performed: no soil profile/compressibility data or settlement limit supplied to this engine; a bearing-pressure PASS does not verify settlement. Supply the data, or set settlementVerifiedByEngineer=true with settlementVerificationRef citing the external check. |
| Groundwater | ⚠️ NOT_VERIFIED | — | — | — | — | Not performed: no groundwater/table depth supplied; buoyancy/uplift and effective-stress effects are not verified. Supply the data, or set groundwaterVerifiedByEngineer=true with groundwaterVerificationRef citing the external check. |

## Checks not performed by this engine
- ⚠️ Settlement: NOT VERIFIED — Not performed: no soil profile/compressibility data or settlement limit supplied to this engine; a bearing-pressure PASS does not verify settlement. Supply the data, or set settlementVerifiedByEngineer=true with settlementVerificationRef citing the external check.
- ⚠️ Groundwater: NOT VERIFIED — Not performed: no groundwater/table depth supplied; buoyancy/uplift and effective-stress effects are not verified. Supply the data, or set groundwaterVerifiedByEngineer=true with groundwaterVerificationRef citing the external check.
- The computed-checks verdict above does not cover these; Overall cannot be PASS until they are closed.

## High-utilization warnings (≥ 90%)
- ⚠️ Soil bearing (GROSS) utilization 97% — technically PASS but with minimal margin. Engineer may consider increasing the plan dimensions (B/L) for robustness.
- ⚠️ One-way shear Z utilization 97% — technically PASS but with minimal margin. Engineer may consider increasing bw or h for robustness.

## Reinforcement (bottom)
- X: 13Ø16 @ 207 mm — As,req 2443 mm², provided 2614 mm² (PASS). Minimum steel governs.
- Z: 11Ø16 @ 208 mm — As,req 2074 mm², provided 2212 mm² (PASS). Minimum steel governs.

## AUTO trials (112 recorded, 1 accepted)
- 2350×2450×500 mm, qmax=170.43 kPa, rejected: bearing FAIL: SLS1 D+L
- 2450×2350×500 mm, qmax=170.43 kPa, rejected: bearing FAIL: SLS1 D+L
- 2250×2650×500 mm, qmax=165.29 kPa, ACCEPTED

## Combinations used
- SLS1 D+L (SLS): DL×1.0, CL×1.0, LL×1.0
- SLS2 D+Lr (SLS): DL×1.0, CL×1.0, LR×1.0
- SLS3 D only (min) (SLS): DL×1.0, CL×1.0
- ULS1 1.4D (ULS): DL×1.4, CL×1.4
- ULS2 1.2D+1.6L+0.5Lr (ULS): DL×1.2, CL×1.2, LL×1.6, LR×0.5
- ULS3 1.2D+1.6Lr+0.5L (ULS): DL×1.2, CL×1.2, LR×1.6, LL×0.5
- ULS4 0.9D (uplift) (ULS): DL×0.9, CL×0.9

## Notes / limits
- ULS net pressure excludes uniform footing self-weight (cancels once); factored backfill pressure on the footing is not separately verified.
- Overall PASS requires every check, including settlement and groundwater; a computed-checks PASS alone is not a complete verification.
- barDiaXMm/barDiaZMm are the footing BOTTOM (mat) bar diameters in X/Z (not pedestal bars); the engine provides exactly those diameters or fails explicitly — it never substitutes another diameter.
- Axes: X/Z in plan, Y down, Fy positive compression; q=N/A+Mz·x/Iz−Mx·z/Ix; Mbase=M+r×F.
- Code basis: ACI 318-19 / ASCE 7-16 load factors (review; SBC edition to be confirmed by engineer). SBC edition/compliance NOT claimed — confirm with responsible engineer.
- Reference-file comparison (Excel/Robot) NOT VERIFIED unless source files are supplied and aligned.
- AUTO: bounded trials (100 mm plan steps, 50 mm thickness steps); NOT VERIFIED items never counted as PASS and did not trigger enlargement.

_Preliminary review aid. Unsupported or missing required input never produces PASS. Final design remains with the responsible engineer._
