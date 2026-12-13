# 🏗️ Industrial Review Agent — project review

⚠️ **Overall: NOT_VERIFIED (2 checks not performed)** · computed: 10 PASS / 3 NA · 2250×2650×500 mm

## Sources
- loads.csv
- spec.txt
- geotech.pdf

## Contradictions (must be resolved by the engineer)
- none

## Missing inputs
- none for computed checks
- ⚠️ settlement: no soil profile / compressibility / settlement limit
- ⚠️ groundwater: no groundwater table depth

## File notes
- geotech.pdf: PDF text via builtin; the ENTIRE extracted text is only 58 chars, yielding just qaKpa, gammaSoilKnM3 — no further detail (soil profile, groundwater, settlement) exists in this source

## Assumptions / conflict-check scope
- Contradiction check scope: the same field stated with different values across files, sanity conflicts inside the merged data, and input/output bottom-bar diameter mismatch (specified barDiaXMm/barDiaZMm vs provided bars). It does not compare values that appear in only one file against external documents.
- barDiaXMm/barDiaZMm are the footing BOTTOM (mat) bar diameters in X/Z, not pedestal bars; the engine provides exactly those diameters or fails explicitly.

## Extracted inputs (provenance)

_bMm/lMm/hMm below are the initial spec (pre-AUTO); AUTO selected 2250×2650×500 mm._

| Field | Value | Source |
|---|---|---|
| loads.DL.fx | 0.0 | loads.csv |
| loads.DL.fy | 325.133 | loads.csv |
| loads.DL.fz | 0.0 | loads.csv |
| loads.DL.mx | 0.0 | loads.csv |
| loads.DL.my | 0.0 | loads.csv |
| loads.DL.mz | 0.0 | loads.csv |
| loads.CL.fx | 0.0 | loads.csv |
| loads.CL.fy | 30.641 | loads.csv |
| loads.CL.fz | 0.0 | loads.csv |
| loads.CL.mx | 0.0 | loads.csv |
| loads.CL.my | 0.0 | loads.csv |
| loads.CL.mz | 0.0 | loads.csv |
| loads.LL.fx | 0.0 | loads.csv |
| loads.LL.fy | 508.356 | loads.csv |
| loads.LL.fz | 0.0 | loads.csv |
| loads.LL.mx | 0.0 | loads.csv |
| loads.LL.my | 0.0 | loads.csv |
| loads.LL.mz | 0.0 | loads.csv |
| loads.LR.fx | 0.0 | loads.csv |
| loads.LR.fy | 0.014 | loads.csv |
| loads.LR.fz | 0.0 | loads.csv |
| loads.LR.mx | 0.0 | loads.csv |
| loads.LR.my | 0.0 | loads.csv |
| loads.LR.mz | 0.0 | loads.csv |
| mode | AUTO | spec.txt |
| fcMpa | 30.0 | spec.txt |
| fyMpa | 420.0 | spec.txt |
| coverMm | 75.0 | spec.txt |
| foundingDepthMm | 1000.0 | spec.txt |
| pedestalBMm | 650.0 | spec.txt |
| pedestalLMm | 650.0 | spec.txt |
| frictionMu | 0.45 | spec.txt |
| bMm (initial spec, pre-AUTO) | 2550.0 | spec.txt |
| lMm (initial spec, pre-AUTO) | 2550.0 | spec.txt |
| hMm (initial spec, pre-AUTO) | 500.0 | spec.txt |
| barDiaXMm | 16.0 | spec.txt |
| barDiaZMm | 16.0 | spec.txt |
| gammaConcreteKnM3 | 24.0 | spec.txt |
| requiredFsSliding | 1.5 | spec.txt |
| requiredFsOverturning | 1.5 | spec.txt |
| lambdaConcrete | 1.0 | spec.txt |
| pedestalOffsetXMm | 0.0 | spec.txt |
| pedestalOffsetZMm | 0.0 | spec.txt |
| clConfirmedDeadType | True | spec.txt |
| allowPartialContact | False | spec.txt |
| pressureBasis | GROSS | spec.txt |
| qaKpa | 170.0 | geotech.pdf |
| gammaSoilKnM3 | 18.0 | geotech.pdf |

# 🏗️ Industrial Review Agent — footing check: Merged project files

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
| One-way shear X | ✅ PASS | 211.13 kN | 336.52 kN | 63% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 Table 22.5.5.1(c), no shear reinforcement: φVc=0.75·0.66·λs·λ·ρw^(1/3)·√f'c·bw·d, λs=0.866 (22.5.5.1.3; 13.2.6.2 permits neglecting it for shallow foundations — applied conservatively), ρw=0.00218 from final 12Ø16, section at d=417 mm from face; demand enveloped over ULS combinations, compression-only pressure. |
| One-way shear Z | ✅ PASS | 280.36 kN | 289.06 kN | 97% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 Table 22.5.5.1(c), no shear reinforcement: φVc=0.75·0.66·λs·λ·ρw^(1/3)·√f'c·bw·d, λs=0.876 (22.5.5.1.3; 13.2.6.2 permits neglecting it for shallow foundations — applied conservatively), ρw=0.00245 from final 11Ø16, section at d=401 mm from face; demand enveloped over ULS combinations, compression-only pressure. |
| Punching shear (incl. unbalanced moment) | ✅ PASS | 0.58 MPa | 1.18 MPa | 49% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 Table 22.6.5.2 with λs=0.871 (22.5.5.1.3; 13.2.6.2 permits neglecting it for two-way isolated footings — applied conservatively); bo=4236 mm, d=409 mm (mean of final-bar depths 417/401), Vu=1007.0 kN, αs=40 interior assumed. |
| Flexure X (bottom) | ✅ PASS | 176.40 kN·m | 373.47 kN·m | 47% | ULS2 1.2D+1.6L+0.5Lr | Mu enveloped over ULS combinations at pedestal face, d=417 mm from final Ø16 bars on 75 mm cover. As,req=2385 mm², provided 12Ø16 (2413 mm²) @ 226 mm. Minimum steel governs. |
| Development/anchorage X | ✅ PASS | 356.92 mm | 725.00 mm | 49% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 §25.4.2 simplified ld (ψt=ψe=1, ψs=0.8 for db=16 mm (≤ 19 mm), cb=83 mm = min(cover+db/2, spacing/2) per §25.4.2.3, Ktr=0, (cb+Ktr)/db capped 2.5, ld ≥ 300 mm); available = cantilever − cover. |
| Flexure Z (bottom) | ✅ PASS | 234.02 kN·m | 328.47 kN·m | 71% | ULS2 1.2D+1.6L+0.5Lr | Mu enveloped over ULS combinations at pedestal face, d=401 mm from final Ø16 bars on 75 mm cover. As,req=2025 mm², provided 11Ø16 (2212 mm²) @ 208 mm. Minimum steel governs. |
| Development/anchorage Z | ✅ PASS | 356.92 mm | 925.00 mm | 39% | ULS2 1.2D+1.6L+0.5Lr | ACI 318-19 §25.4.2 simplified ld (ψt=ψe=1, ψs=0.8 for db=16 mm (≤ 19 mm), cb=83 mm = min(cover+db/2, spacing/2) per §25.4.2.3, Ktr=0, (cb+Ktr)/db capped 2.5, ld ≥ 300 mm); available = cantilever − cover. |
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
- X: 12Ø16 @ 226 mm — As,req 2385 mm², provided 2413 mm² (PASS). Minimum steel governs.
- Z: 11Ø16 @ 208 mm — As,req 2025 mm², provided 2212 mm² (PASS). Minimum steel governs.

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
