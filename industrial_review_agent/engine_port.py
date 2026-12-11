"""Isolated-footing checks for the Industrial Review Agent (Archil v0.1).

This is a faithful Python port of the interface and documented formulas of
Footing Design Pro's pure-Kotlin engine
(footing-design-pro-android/engine/.../Engine.kt + Model.kt), which Omar
validated against his manual calculations on 2026-12-11. It exists so the
agent can run anywhere (Archil sandbox / laptop) without an Android/JVM
toolchain. Same JSON schema, same 14 load cases, same default combinations,
same PASS / FAIL / NOT_VERIFIED / NA semantics: unsupported or missing
required input never produces PASS.

Conventions (identical to the Kotlin engine):
- Axes: X along footing width B, Z along length L, Y vertical.
  Positive Fy = downward compression; negative Fy = uplift.
- Reactions are given at the TOP of footing and transformed once to the
  base: Mx,base = Mx + h*Fz ; Mz,base = Mz - h*Fx.
- Footing + backfill weight added once, at service level, for soil checks.
- Biaxial partial contact is NOT VERIFIED (no invented distribution).
- RC checks use factored pressure from column loads only.
Code basis: ACI 318-19 provisions cited per check; ASCE 7-16 style load
factors. SBC edition/compliance is NOT claimed.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

EPS = 1e-9
LOAD_CASES = ["SEIS_L", "SEIS_R", "DL", "LR", "CL", "WL1", "WL2",
              "WR1", "WR2", "WE1", "WE2", "T1", "T2", "LL"]
AMBIGUOUS = ["SEIS_L", "SEIS_R", "WL1", "WL2", "WR1", "WR2",
             "WE1", "WE2", "T1", "T2"]
PASS, FAIL, NOT_VERIFIED, NA = "PASS", "FAIL", "NOT_VERIFIED", "NA"


def default_combinations() -> list[dict]:
    """Documented defaults from Model.kt; SEIS/W/T deliberately excluded."""
    return [
        {"id": "SLS1 D+L", "level": "SLS", "factors": {"DL": 1.0, "CL": 1.0, "LL": 1.0}},
        {"id": "SLS2 D+Lr", "level": "SLS", "factors": {"DL": 1.0, "CL": 1.0, "LR": 1.0}},
        {"id": "SLS3 D only (min)", "level": "SLS", "factors": {"DL": 1.0, "CL": 1.0}},
        {"id": "ULS1 1.4D", "level": "ULS", "factors": {"DL": 1.4, "CL": 1.4}},
        {"id": "ULS2 1.2D+1.6L+0.5Lr", "level": "ULS",
         "factors": {"DL": 1.2, "CL": 1.2, "LL": 1.6, "LR": 0.5}},
        {"id": "ULS3 1.2D+1.6Lr+0.5L", "level": "ULS",
         "factors": {"DL": 1.2, "CL": 1.2, "LR": 1.6, "LL": 0.5}},
        {"id": "ULS4 0.9D (uplift)", "level": "ULS", "factors": {"DL": 0.9, "CL": 0.9}},
    ]


DEFAULTS = {
    "schemaVersion": 1, "name": "Untitled footing", "mode": "MANUAL",
    "loads": {}, "combinations": [], "clConfirmedDeadType": False,
    "bMm": 2500.0, "lMm": 2500.0, "hMm": 500.0,
    "pedestalBMm": 650.0, "pedestalLMm": 650.0,
    "pedestalOffsetXMm": 0.0, "pedestalOffsetZMm": 0.0,
    "coverMm": 75.0, "barDiaXMm": 16.0, "barDiaZMm": 16.0,
    "qaKpa": 170.0, "pressureBasis": "GROSS", "foundingDepthMm": 1000.0,
    "gammaSoilKnM3": 18.0, "gammaConcreteKnM3": 24.0, "frictionMu": 0.45,
    "requiredFsSliding": 1.5, "requiredFsOverturning": 1.5,
    "allowPartialContact": False,
    "fcMpa": 30.0, "fyMpa": 410.0, "lambdaConcrete": 1.0,
    "codeBasis": "ACI 318-19 / ASCE 7-16 load factors (review; SBC edition "
                 "to be confirmed by engineer)",
}


def normalize(raw: dict) -> tuple[dict, list[str]]:
    """Merge input over engine defaults; report gaps instead of hiding them."""
    p = dict(DEFAULTS)
    gaps: list[str] = []
    for key in DEFAULTS:
        if key in raw:
            p[key] = raw[key]
        elif key not in ("combinations", "codeBasis", "name", "schemaVersion"):
            gaps.append(f"missing '{key}' — engine default {DEFAULTS[key]!r} assumed")
    for case in raw.get("loads", {}):
        if case not in LOAD_CASES:
            gaps.append(f"unknown load case '{case}'")
    if not raw.get("loads"):
        gaps.append("no load cases supplied")
    return p, gaps


def load_vec(p: dict, case: str) -> dict:
    v = p["loads"].get(case, {})
    return {k: float(v.get(k, 0.0)) for k in ("fx", "fy", "fz", "mx", "my", "mz")}


def is_zero(v: dict) -> bool:
    return all(abs(v[k]) <= EPS for k in v)


def combine(p: dict, combo: dict) -> dict:
    r = {k: 0.0 for k in ("fx", "fy", "fz", "mx", "my", "mz")}
    for name, f in combo["factors"].items():
        if name in LOAD_CASES:
            v = load_vec(p, name)
            for k in r:
                r[k] += v[k] * f
    return r


def validate(p: dict) -> list[str]:
    e: list[str] = []

    def pos(name: str, v: float) -> None:
        if not math.isfinite(v) or v <= 0:
            e.append(f"{name} must be > 0")

    for name, key in [("B", "bMm"), ("L", "lMm"), ("h", "hMm"),
                      ("pedestal B", "pedestalBMm"), ("pedestal L", "pedestalLMm"),
                      ("qa", "qaKpa"), ("f'c", "fcMpa"), ("fy", "fyMpa")]:
        pos(name, float(p[key]))
    if p["coverMm"] < 0:
        e.append("cover must be >= 0")
    if p["pedestalBMm"] > p["bMm"]:
        e.append("pedestal B exceeds footing B")
    if p["pedestalLMm"] > p["lMm"]:
        e.append("pedestal L exceeds footing L")
    if abs(p["pedestalOffsetXMm"]) + p["pedestalBMm"] / 2 > p["bMm"] / 2:
        e.append("pedestal offset X puts pedestal outside footing")
    if abs(p["pedestalOffsetZMm"]) + p["pedestalLMm"] / 2 > p["lMm"] / 2:
        e.append("pedestal offset Z puts pedestal outside footing")
    d_min = p["hMm"] - p["coverMm"] - max(p["barDiaXMm"], p["barDiaZMm"]) * 1.5
    if d_min <= 50:
        e.append("effective depth too small (h/cover/bar diameters)")
    if p["frictionMu"] < 0:
        e.append("friction coefficient must be >= 0")
    if p["foundingDepthMm"] < 0:
        e.append("founding depth must be >= 0")
    for k in p["loads"]:
        if k not in LOAD_CASES:
            e.append(f"unknown load case {k}")
        if any(not math.isfinite(x) for x in load_vec(p, k).values()):
            e.append(f"non-finite load in {k}")
    return e


def footing_weight(p, b, l, h):
    return b * l * h * p["gammaConcreteKnM3"]


def backfill_weight(p, b, l, h):
    depth = max(0.0, p["foundingDepthMm"] / 1000.0 - h)
    area = max(0.0, b * l - (p["pedestalBMm"] / 1000.0) * (p["pedestalLMm"] / 1000.0))
    return area * depth * p["gammaSoilKnM3"]


@dataclass
class BaseLoad:
    p: float
    ex: float
    ez: float
    h_kn: float
    my: float


def to_base(v, p, b, l, h, include_weights) -> BaseLoad:
    mx_base = v["mx"] + h * v["fz"]
    mz_base = v["mz"] - h * v["fx"]
    total = v["fy"]
    if include_weights:
        total += footing_weight(p, b, l, h) + backfill_weight(p, b, l, h)
    ex = mz_base / total + p["pedestalOffsetXMm"] / 1000.0 if abs(total) > EPS else 0.0
    ez = mx_base / total + p["pedestalOffsetZMm"] / 1000.0 if abs(total) > EPS else 0.0
    return BaseLoad(total, ex, ez, math.hypot(v["fx"], v["fz"]), v["my"])


def soil_pressure(p_kn, ex, ez, b, l):
    """(qmax, qmin, partial, supported) kPa — Engine.kt soilPressure()."""
    if p_kn <= EPS:
        return 0.0, p_kn / (b * l), True, True
    a = b * l
    kx, kz = abs(ex) > b / 6, abs(ez) > l / 6
    if not kx and not kz:
        q0 = p_kn / a
        dq = q0 * (6 * abs(ex) / b + 6 * abs(ez) / l)
        return q0 + dq, q0 - dq, False, True
    if kx and kz:
        return math.nan, math.nan, True, False
    if kx:
        lc = 3 * (b / 2 - abs(ex))
        return (math.inf, 0.0, True, True) if lc <= 0 else (2 * p_kn / (l * lc), 0.0, True, True)
    lc = 3 * (l / 2 - abs(ez))
    return (math.inf, 0.0, True, True) if lc <= 0 else (2 * p_kn / (b * lc), 0.0, True, True)


@dataclass
class Check:
    id: str
    title: str
    status: str
    demand: float | None = None
    capacity: float | None = None
    unit: str = ""
    combination: str = ""
    reason: str = ""

    def as_dict(self):
        return {"id": self.id, "title": self.title, "status": self.status,
                "demand": self.demand, "capacity": self.capacity,
                "unit": self.unit, "combination": self.combination,
                "reason": self.reason}


@dataclass
class Result:
    overall: str
    b_mm: float
    l_mm: float
    h_mm: float
    checks: list = field(default_factory=list)
    reinforcement: list = field(default_factory=list)
    trials: list = field(default_factory=list)
    combinations_used: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    preliminary: bool = True

    def as_dict(self):
        return {"overall": self.overall, "bMm": self.b_mm, "lMm": self.l_mm,
                "hMm": self.h_mm, "preliminary": self.preliminary,
                "checks": [c.as_dict() for c in self.checks],
                "reinforcement": self.reinforcement, "trials": self.trials,
                "combinationsUsed": self.combinations_used, "notes": self.notes}


def design_flexure(p, mu, width_mm, d_mm, h_mm, cantilever_mm, direction):
    """ACI 318-19 flexure + minimum steel + bar selection (Engine.kt)."""
    phi = 0.9
    rn = mu * 1e6 / (phi * width_mm * d_mm * d_mm)
    disc = 1 - 2 * rn / (0.85 * p["fcMpa"])
    as_flex = math.inf if disc < 0 else (
        (0.85 * p["fcMpa"] / p["fyMpa"]) * (1 - math.sqrt(disc)) * width_mm * d_mm)
    as_min = 0.0018 * width_mm * h_mm  # ACI 318-19 §7.6.1 / §24.4
    as_req = max(as_flex, as_min)
    for dia in (12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 25.0):
        area = math.pi * dia * dia / 4
        count = max(2, math.ceil(as_req / area))
        count = max(count, math.ceil((width_mm - 2 * p["coverMm"]) / 450.0) + 1)
        spacing = ((width_mm - 2 * p["coverMm"] - dia) / (count - 1)
                   if count > 1 else width_mm)
        if spacing < max(75.0, 1.5 * dia):
            continue
        cb = p["coverMm"] + dia / 2
        ld = (p["fyMpa"] / (1.1 * p["lambdaConcrete"] * math.sqrt(p["fcMpa"]))
              * dia / min(2.5, cb / dia))  # ACI Eq. 25.4.2.3a simplified
        return {"direction": direction, "face": "BOTTOM",
                "asRequiredMm2": as_req, "asProvidedMm2": count * area,
                "barDiaMm": dia, "barCount": count, "spacingMm": spacing,
                "developmentLengthMm": ld,
                "availableLengthMm": cantilever_mm - p["coverMm"],
                "status": PASS if math.isfinite(as_flex) and count * area >= as_req else FAIL,
                "note": "Minimum steel governs." if as_min > as_flex
                        else "Flexural steel governs."}
    return {"direction": direction, "face": "BOTTOM", "asRequiredMm2": as_req,
            "asProvidedMm2": 0.0, "barDiaMm": 0.0, "barCount": 0,
            "spacingMm": 0.0, "developmentLengthMm": 0.0,
            "availableLengthMm": cantilever_mm - p["coverMm"], "status": FAIL,
            "note": "No bar arrangement satisfies spacing limits — increase thickness/plan."}


def evaluate(p, b_mm, l_mm, h_mm, combos, trials=None) -> Result:
    b, l, h = b_mm / 1000, l_mm / 1000, h_mm / 1000
    checks: list[Check] = []
    notes: list[str] = []
    sls = [c for c in combos if c["level"] == "SLS"]
    uls = [c for c in combos if c["level"] == "ULS"]

    covered = {k for c in combos for k in c["factors"]}
    uncovered = [c for c in AMBIGUOUS
                 if not is_zero(load_vec(p, c)) and c not in covered]
    cl_issue = not is_zero(load_vec(p, "CL")) and not p["clConfirmedDeadType"]
    if uncovered:
        checks.append(Check("coverage", "Load combination coverage", NOT_VERIFIED,
                            reason=f"Non-zero {', '.join(uncovered)} not covered by any "
                                   "combination; meaning/concurrency not assumed. "
                                   "Add explicit combinations."))
    elif cl_issue:
        checks.append(Check("coverage", "Load combination coverage", NOT_VERIFIED,
                            reason="CL is non-zero but not confirmed as dead-type; "
                                   "default factors treat it as dead-type only under "
                                   "that assumption."))
    else:
        checks.append(Check("coverage", "Load combination coverage", PASS,
                            reason="All non-zero cases covered by explicit combinations."))
    if not sls or not uls:
        checks.append(Check("combos", "SLS/ULS combinations present", NOT_VERIFIED,
                            reason="Both SLS and ULS combinations are required."))

    worst_qmax, worst_qcombo = -math.inf, ""
    worst_qmin = math.inf
    bearing_unsupported = partial_seen = uplift_seen = False
    min_fs_slide, slide_combo, any_horizontal = math.inf, "", False
    min_fs_over, over_combo = math.inf, ""
    overburden = p["gammaSoilKnM3"] * (p["foundingDepthMm"] / 1000.0)
    for c in sls:
        base = to_base(combine(p, c), p, b, l, h, include_weights=True)
        qmax0, qmin0, partial, supported = soil_pressure(base.p, base.ex, base.ez, b, l)
        bearing_unsupported |= not supported
        partial_seen |= partial and base.p > EPS
        uplift_seen |= base.p <= EPS
        adj = overburden if p["pressureBasis"] == "NET" else 0.0
        if supported and qmax0 - adj > worst_qmax:
            worst_qmax, worst_qcombo = qmax0 - adj, c["id"]
        if supported:
            worst_qmin = min(worst_qmin, qmin0 - adj)
        if base.h_kn > EPS:
            any_horizontal = True
            fs = p["frictionMu"] * base.p / base.h_kn if base.p > 0 else 0.0
            if fs < min_fs_slide:
                min_fs_slide, slide_combo = fs, c["id"]
        for e, d in ((base.ex, b), (base.ez, l)):
            if abs(e) > EPS and base.p > EPS:
                fs = (d / 2) / abs(e)
                if fs < min_fs_over:
                    min_fs_over, over_combo = fs, c["id"]
        if abs(base.my) > 1e-6:
            notes.append(f"Torsion My in {c['id']} is not verified by this engine.")

    if bearing_unsupported:
        checks.append(Check("bearing", f"Soil bearing ({p['pressureBasis']})",
                            NOT_VERIFIED, capacity=p["qaKpa"], unit="kPa",
                            reason="Biaxial partial contact — pressure distribution "
                                   "not supported; not invented."))
    elif worst_qmax == -math.inf:
        checks.append(Check("bearing", "Soil bearing", NOT_VERIFIED,
                            capacity=p["qaKpa"], unit="kPa",
                            reason="No SLS combination evaluated."))
    else:
        checks.append(Check("bearing", f"Soil bearing ({p['pressureBasis']})",
                            PASS if worst_qmax <= p["qaKpa"] else FAIL,
                            worst_qmax, p["qaKpa"], "kPa", worst_qcombo,
                            f"Net pressure = gross − γ·Df ({overburden:.1f} kPa)."
                            if p["pressureBasis"] == "NET" else
                            "Gross pressure incl. footing + backfill weight."))

    if uplift_seen:
        checks.append(Check("uplift", "Uplift / contact", FAIL, worst_qmin, 0.0,
                            "kPa", reason="Net uplift (P ≤ 0) in an SLS combination."))
    elif bearing_unsupported:
        checks.append(Check("uplift", "Uplift / contact", NOT_VERIFIED,
                            reason="Biaxial partial contact unsupported."))
    elif partial_seen and not p["allowPartialContact"]:
        checks.append(Check("uplift", "Uplift / contact", FAIL, 0.0, 0.0, "kPa",
                            reason="Partial contact (resultant outside kern) and "
                                   "partial contact not allowed."))
    elif partial_seen:
        checks.append(Check("uplift", "Uplift / contact", PASS, 0.0, 0.0, "kPa",
                            reason="Partial contact explicitly allowed; uniaxial qmax used."))
    else:
        checks.append(Check("uplift", "Uplift / contact", PASS, worst_qmin, 0.0,
                            "kPa", reason="Full contact, qmin ≥ 0."))

    if not any_horizontal:
        checks.append(Check("sliding", "Sliding", NA,
                            reason="Zero horizontal demand in all SLS combinations."))
    else:
        checks.append(Check("sliding", "Sliding",
                            PASS if min_fs_slide >= p["requiredFsSliding"] else FAIL,
                            min_fs_slide, p["requiredFsSliding"], "FS", slide_combo,
                            f"FS = μ·P/H, μ={p['frictionMu']} (passive pressure ignored)."))
    if min_fs_over == math.inf:
        checks.append(Check("overturning", "Overturning", NA,
                            reason="No eccentricity in SLS combinations."))
    else:
        checks.append(Check("overturning", "Overturning",
                            PASS if min_fs_over >= p["requiredFsOverturning"] else FAIL,
                            min_fs_over, p["requiredFsOverturning"], "FS", over_combo,
                            "FS = (D/2)/|e| resultant method."))

    d_x = h_mm - p["coverMm"] - p["barDiaXMm"] / 2
    d_z = h_mm - p["coverMm"] - p["barDiaXMm"] - p["barDiaZMm"] / 2
    d_avg = (d_x + d_z) / 2
    gov, gov_pu, gov_ex, gov_ez, gov_mx, gov_mz = None, -math.inf, 0.0, 0.0, 0.0, 0.0
    for c in uls:
        v = combine(p, c)
        base = to_base(v, p, b, l, h, include_weights=False)
        if base.p > gov_pu:
            gov, gov_pu, gov_ex, gov_ez = c, base.p, base.ex, base.ez
            gov_mx, gov_mz = v["mx"] + h * v["fz"], v["mz"] - h * v["fx"]

    rc_unsupported = None
    if gov is None or gov_pu <= EPS:
        rc_unsupported = "No positive factored axial load."
    elif abs(gov_ex) > b / 6 or abs(gov_ez) > l / 6:
        rc_unsupported = ("Factored resultant outside kern — RC pressure "
                          "distribution not verified.")

    reinf: list[dict] = []
    if rc_unsupported:
        for cid, title in [("shearX", "One-way shear X"), ("shearZ", "One-way shear Z"),
                           ("punching", "Punching shear"), ("flexureX", "Flexure X"),
                           ("flexureZ", "Flexure Z")]:
            checks.append(Check(cid, title, NOT_VERIFIED, reason=rc_unsupported))
    else:
        combo_id = gov["id"]
        ped_b, ped_l = p["pedestalBMm"] / 1000, p["pedestalLMm"] / 1000
        ox, oz = p["pedestalOffsetXMm"] / 1000, p["pedestalOffsetZMm"] / 1000

        def q_at(x, z):
            return gov_pu / (b * l) * (1 + 12 * gov_ex * x / b**2 + 12 * gov_ez * z / l**2)

        def integrate(x0, x1, z0, z1, lever):
            n, s = 48, 0.0
            dx, dz = (x1 - x0) / n, (z1 - z0) / n
            for i in range(n):
                for j in range(n):
                    x, z = x0 + (i + 0.5) * dx, z0 + (j + 0.5) * dz
                    s += q_at(x, z) * lever(x, z) * dx * dz
            return s

        for dir_x in (True, False):
            d_mm = d_x if dir_x else d_z
            d_m = d_mm / 1000
            if dir_x:
                x1, x2 = ox + ped_b / 2 + d_m, ox - ped_b / 2 - d_m
                vu = max(integrate(x1, b / 2, -l / 2, l / 2, lambda x, z: 1.0)
                         if x1 < b / 2 else 0.0,
                         integrate(-b / 2, x2, -l / 2, l / 2, lambda x, z: 1.0)
                         if x2 > -b / 2 else 0.0)
                width_mm = l_mm
            else:
                z1, z2 = oz + ped_l / 2 + d_m, oz - ped_l / 2 - d_m
                vu = max(integrate(-b / 2, b / 2, z1, l / 2, lambda x, z: 1.0)
                         if z1 < l / 2 else 0.0,
                         integrate(-b / 2, b / 2, -l / 2, z2, lambda x, z: 1.0)
                         if z2 > -l / 2 else 0.0)
                width_mm = b_mm
            phi_vc = (0.75 * 0.17 * p["lambdaConcrete"] * math.sqrt(p["fcMpa"])
                      * width_mm * d_mm / 1000.0)  # ACI 318-19 §22.5
            checks.append(Check("shearX" if dir_x else "shearZ",
                                f"One-way shear {'X' if dir_x else 'Z'}",
                                PASS if vu <= phi_vc else FAIL, vu, phi_vc, "kN",
                                combo_id, "ACI 318-19 §22.5, φVc=0.75·0.17λ√f'c·b·d, "
                                          "section at d from face."))

        b1, b2 = p["pedestalBMm"] + d_avg, p["pedestalLMm"] + d_avg
        bo = 2 * (b1 + b2)
        vu_p = max(0.0, gov_pu - gov_pu / (b * l) * (b1 / 1000) * (b2 / 1000))
        beta = (max(p["pedestalBMm"], p["pedestalLMm"])
                / min(p["pedestalBMm"], p["pedestalLMm"]))
        vc = (min(0.33, min(0.17 * (1 + 2 / beta),
                            0.083 * (40.0 * d_avg / bo + 2)))
              * p["lambdaConcrete"] * math.sqrt(p["fcMpa"]))
        phi_vc_stress = 0.75 * vc
        gamma_v = 1 - 1.0 / (1.0 + (2.0 / 3.0) * math.sqrt(b1 / b2))
        j = (d_avg * b1**3 / 6 + b2 * d_avg**3 / 6
             + d_avg * b2 * (b1 / 2) ** 2 * 2)
        v_demand = vu_p * 1000 / (bo * d_avg) + (
            gamma_v * math.hypot(gov_mx, gov_mz) * 1e6 * (b1 / 2) / j if j > 0 else 0.0)
        checks.append(Check("punching", "Punching shear (incl. unbalanced moment)",
                            PASS if v_demand <= phi_vc_stress else FAIL,
                            v_demand, phi_vc_stress, "MPa", combo_id,
                            f"ACI 318-19 §22.6; bo={bo:.0f} mm, αs=40 interior "
                            f"assumed, γv={gamma_v:.2f}, J approximated."))

        for dir_x in (True, False):
            d_mm = d_x if dir_x else d_z
            width_mm = l_mm if dir_x else b_mm
            if dir_x:
                xf, xf2 = ox + ped_b / 2, ox - ped_b / 2
                mu = max(integrate(xf, b / 2, -l / 2, l / 2, lambda x, z, f=xf: x - f),
                         integrate(-b / 2, xf2, -l / 2, l / 2, lambda x, z, f=xf2: f - x))
            else:
                zf, zf2 = oz + ped_l / 2, oz - ped_l / 2
                mu = max(integrate(-b / 2, b / 2, zf, l / 2, lambda x, z, f=zf: z - f),
                         integrate(-b / 2, b / 2, -l / 2, zf2, lambda x, z, f=zf2: f - z))
            cantilever = ((b_mm - p["pedestalBMm"]) if dir_x
                          else (l_mm - p["pedestalLMm"])) / 2 - abs(
                              p["pedestalOffsetXMm"] if dir_x else p["pedestalOffsetZMm"])
            r = design_flexure(p, mu, width_mm, d_mm, h_mm, cantilever,
                               "X" if dir_x else "Z")
            reinf.append(r)
            checks.append(Check("flexureX" if dir_x else "flexureZ",
                                f"Flexure {'X' if dir_x else 'Z'} (bottom)",
                                r["status"], mu, None, "kN·m", combo_id,
                                f"As,req={r['asRequiredMm2']:.0f} mm², provided "
                                f"{r['barCount']}Ø{r['barDiaMm']:.0f} "
                                f"({r['asProvidedMm2']:.0f} mm²) @ "
                                f"{r['spacingMm']:.0f} mm. {r['note']}"))
            checks.append(Check("anchorageX" if dir_x else "anchorageZ",
                                f"Development/anchorage {'X' if dir_x else 'Z'}",
                                PASS if r["developmentLengthMm"]
                                <= r["availableLengthMm"] else FAIL,
                                r["developmentLengthMm"], r["availableLengthMm"],
                                "mm", combo_id,
                                "ACI 318-19 §25.4 simplified ld (ψt=ψe=1, Ktr=0, "
                                "(cb)/db capped 2.5); available = cantilever − cover."))

        uplift_combo = min(uls, key=lambda c: combine(p, c)["fy"]) if uls else None
        top_needed = (uplift_combo is not None
                      and combine(p, uplift_combo)["fy"] < gov_pu * 0.5
                      and (abs(gov_ex) > b / 12 or abs(gov_ez) > l / 12))
        checks.append(Check("topSteel", "Top reinforcement",
                            NOT_VERIFIED if top_needed else NA,
                            reason="Hogging/uplift-type demand indicated; top mat "
                                   "design not verified by this engine version."
                            if top_needed else
                            "No hogging demand indicated under governing "
                            "combinations; minimum bottom steel governs."))

    overall = (FAIL if any(c.status == FAIL for c in checks)
               else NOT_VERIFIED if any(c.status == NOT_VERIFIED for c in checks)
               else PASS)
    notes.append(f"Code basis: {p['codeBasis']}. SBC edition/compliance NOT "
                 "claimed — confirm with responsible engineer.")
    notes.append("Reference-file comparison (Excel/Robot) NOT VERIFIED unless "
                 "source files are supplied and aligned.")
    return Result(overall, b_mm, l_mm, h_mm, checks, reinf, trials or [],
                  combos, notes, preliminary=overall != PASS)


def auto_size(p, combos) -> Result:
    """Bounded AUTO search, mirroring Engine.kt autoSize()."""
    trials: list[dict] = []
    min_b = math.ceil((p["pedestalBMm"] + 300) / 50.0) * 50
    min_l = math.ceil((p["pedestalLMm"] + 300) / 50.0) * 50
    ratio = p["bMm"] / p["lMm"]
    candidates = [(bb, ll)
                  for bb in range(int(min_b), 8001, 100)
                  for ll in range(int(min_l), 8001, 100)
                  if ratio * 0.8 <= bb / ll <= ratio * 1.25]
    candidates.sort(key=lambda t: (t[0] * t[1], abs(t[0] - t[1])))
    h = float(p["hMm"])
    best: Result | None = None
    while h <= 2000:
        accepted_found = False
        for cb, cl in candidates:
            r = evaluate(p, float(cb), float(cl), h, combos)
            bearing = next((c for c in r.checks if c.id == "bearing"), None)
            hard_fail = [c for c in r.checks if c.status == FAIL]
            accepted = not hard_fail and bearing is not None and bearing.status == PASS
            if len(trials) < 60 or accepted:
                trials.append({
                    "bMm": cb, "lMm": cl, "hMm": h,
                    "qMaxKpa": bearing.demand if bearing else None,
                    "footingWeightKn": footing_weight(p, cb / 1000, cl / 1000, h / 1000),
                    "backfillWeightKn": backfill_weight(p, cb / 1000, cl / 1000, h / 1000),
                    "governing": hard_fail[0].title if hard_fail
                                 else (bearing.title if bearing else ""),
                    "accepted": accepted,
                    "rejectionReason": "" if accepted else (
                        "; ".join(f"{c.title}: {c.reason}" for c in hard_fail)
                        or "bearing not verified/pass")})
            if accepted:
                best, accepted_found = r, True
                break
            if (bearing is not None and bearing.status == PASS and hard_fail and
                    all(c.id.startswith(("shear", "punching", "flexure"))
                        for c in hard_fail)):
                best = r
                break
        if accepted_found:
            break
        if best is not None and not any(c.status == FAIL for c in best.checks):
            break
        h += 50
        if best is not None and h > p["hMm"] + 1000:
            break
        best = None
    r = best or evaluate(p, p["bMm"], p["lMm"], p["hMm"], combos)
    r.trials = trials
    r.notes = r.notes + ["AUTO: bounded trials (100 mm plan steps, 50 mm "
                         "thickness steps); NOT VERIFIED items never counted as "
                         "PASS and did not trigger enlargement."]
    return r


def design(raw: dict) -> tuple[Result, list[str]]:
    """Entry point: returns (result, input gaps)."""
    p, gaps = normalize(raw)
    combos = p["combinations"] or default_combinations()
    errors = validate(p)
    if errors:
        return Result(NOT_VERIFIED, p["bMm"], p["lMm"], p["hMm"],
                      [Check("input", "Input validation", NOT_VERIFIED,
                             reason="; ".join(errors))],
                      [], [], combos,
                      ["Invalid input — no design performed."], True), gaps
    if p["mode"] == "AUTO":
        return auto_size(p, combos), gaps
    return evaluate(p, p["bMm"], p["lMm"], p["hMm"], combos), gaps
