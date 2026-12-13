"""Isolated-footing checks for the Industrial Review Agent.

Python mirror of the Footing Design Pro desktop engine (engine.js), after
the competition validation pack (RC-01..03, ST-00..05, EXT-01).

Conventions (validation pack):
- Axes: X and Z in plan, Y positive DOWNWARD, Fy positive in compression.
  B along X, L along Z.
    q(x,z) = N/A + Mz*x/Iz - Mx*z/Ix   (full-contact trial plane)
    Mbase  = Minput + r x F            (r: base centre -> load point;
                                        load above base has r_y < 0)
- Soil pressure is a compression-only linear plane over the contact
  polygon (uniaxial AND biaxial partial contact), enforcing force and
  both moment equilibria; tension is never clipped away silently.
- Missing input (absent core field, or a blank/null component inside a
  supplied load case) is NOT zero: affected combinations are excluded
  and the result is NOT_VERIFIED, never PASS.
- A combination may carry atBase/includeWeights=False (PRECOMBINED
  resultant at the base, no transfer, no added weights).
- Settlement and groundwater are NOT computed by this engine. They are
  reported NOT_VERIFIED (not performed) unless the engineer attests an
  external verification with a reference; computed-checks PASS alone is
  never presented as a complete Overall PASS.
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
COMPS = ("fx", "fy", "fz", "mx", "my", "mz")
PASS, FAIL, NOT_VERIFIED, NA = "PASS", "FAIL", "NOT_VERIFIED", "NA"


def default_combinations() -> list[dict]:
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
    # optional extensions (absent in older files => defaults, not a gap)
    "includeSelfWeight": True, "includeBackfill": True, "centralWeightKn": 0.0,
    "loadPointMm": None, "effectiveDepthMm": None,
    "autoSquareOnly": False, "autoMinMm": None, "autoMaxMm": None,
    "autoStepMm": 100.0, "autoCriterion": "ALL_CHECKS",
    # settlement/groundwater are not computed here; only an explicit
    # engineer attestation WITH a reference closes them (see evaluate)
    "settlementVerifiedByEngineer": False, "settlementVerificationRef": "",
    "groundwaterVerifiedByEngineer": False, "groundwaterVerificationRef": "",
    "codeBasis": "ACI 318-19 / ASCE 7-16 load factors (review; SBC edition "
                 "to be confirmed by engineer)",
}
CORE_KEYS = ["mode", "loads", "clConfirmedDeadType", "bMm", "lMm", "hMm",
             "pedestalBMm", "pedestalLMm", "pedestalOffsetXMm",
             "pedestalOffsetZMm", "coverMm", "barDiaXMm", "barDiaZMm",
             "qaKpa", "pressureBasis", "foundingDepthMm", "gammaSoilKnM3",
             "gammaConcreteKnM3", "frictionMu", "requiredFsSliding",
             "requiredFsOverturning", "allowPartialContact", "fcMpa",
             "fyMpa", "lambdaConcrete"]


def safe_number(v):
    """float(v) or None — never raises. Booleans, blank strings and
    non-numeric text ("abc") are invalid input, not numbers; a numeric
    string ("2500") is accepted. External review 2026-12-14:
    {"bMm": "abc"} must yield NOT_VERIFIED, not a ValueError crash."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, str):
        v = v.strip()
        if not v:
            return None
    try:
        out = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) else None


NUMERIC_KEYS = ["bMm", "lMm", "hMm", "pedestalBMm", "pedestalLMm",
                "pedestalOffsetXMm", "pedestalOffsetZMm", "coverMm",
                "barDiaXMm", "barDiaZMm", "qaKpa", "foundingDepthMm",
                "gammaSoilKnM3", "gammaConcreteKnM3", "frictionMu",
                "requiredFsSliding", "requiredFsOverturning", "fcMpa",
                "fyMpa", "lambdaConcrete", "centralWeightKn",
                "autoStepMm"]


def missing_components(raw: dict) -> list[str]:
    out = []
    loads = raw.get("loads") if isinstance(raw, dict) else None
    for case, v in (loads or {}).items() if isinstance(loads, dict) else []:
        if not isinstance(v, dict):
            out.append(f"{case} (load case is not an object)")
            continue
        for k in COMPS:
            if k not in v or v[k] is None or v[k] == "":
                out.append(f"{case}.{k}")
    return out


def normalize(raw: dict) -> tuple[dict, list[str]]:
    if not isinstance(raw, dict):
        raw = {}
    p = dict(DEFAULTS)
    gaps: list[str] = []
    for key in DEFAULTS:
        if key in raw:
            p[key] = raw[key]
    # Coerce numeric fields safely: numeric strings become floats,
    # invalid text becomes NaN so validate() reports it (NOT_VERIFIED)
    # instead of crashing downstream comparisons/formatting.
    for key in NUMERIC_KEYS:
        if key in raw and raw[key] is not None:
            num = safe_number(raw[key])
            p[key] = num if num is not None else math.nan
    for key in ("effectiveDepthMm", "autoMinMm", "autoMaxMm"):
        if p.get(key) is not None:
            num = safe_number(p[key])
            p[key] = num if num is not None else math.nan
    for key in CORE_KEYS:
        if key not in raw:
            gaps.append(f"missing '{key}' — engine default {DEFAULTS[key]!r} "
                        "assumed for indicative numbers only; result NOT VERIFIED")
    for case in raw.get("loads", {}) if isinstance(raw.get("loads"), dict) else {}:
        if case not in LOAD_CASES:
            gaps.append(f"unknown load case '{case}'")
    if not raw.get("loads"):
        gaps.append("no load cases supplied")
    for m in missing_components(raw):
        gaps.append(f"missing load component '{m}' (blank is not zero) — "
                    "combinations using it are not evaluated")
    return p, gaps


def load_vec(p: dict, case: str) -> dict:
    loads = p.get("loads") if isinstance(p.get("loads"), dict) else {}
    v = loads.get(case, {}) or {}
    if not isinstance(v, dict):
        v = {}
    return {k: (safe_number(v.get(k)) or 0.0) for k in COMPS}


def is_zero(v: dict) -> bool:
    return all(abs(v[k]) <= EPS for k in v)


def combine(p: dict, combo: dict) -> dict:
    r = {k: 0.0 for k in COMPS}
    for name, f in (combo.get("factors") or {}).items():
        factor = safe_number(f)
        if name in LOAD_CASES and factor is not None:
            v = load_vec(p, name)
            for k in r:
                r[k] += v[k] * factor
    return r


def combo_missing(combo: dict, missing: list[str]) -> list[str]:
    bad = []
    for name, f in (combo.get("factors") or {}).items():
        if safe_number(f) is None:
            bad.append(f"invalid factor for '{name}' (not a number)")
            continue
        if not safe_number(f):
            continue
        if name not in LOAD_CASES:
            bad.append(f"unknown load case '{name}'")
            continue
        bad += [m for m in missing if m.startswith(name + ".")]
    return bad


def validate(p: dict) -> list[str]:
    e: list[str] = []

    def pos(name: str, v) -> None:
        num = safe_number(v)
        if num is None or num <= 0:
            e.append(f"{name} must be a number > 0 (blank is not zero)")

    for name, key in [("B", "bMm"), ("L", "lMm"), ("h", "hMm"),
                      ("pedestal B", "pedestalBMm"), ("pedestal L", "pedestalLMm"),
                      ("qa", "qaKpa"), ("f'c", "fcMpa"), ("fy", "fyMpa"),
                      ("bottom bar diameter X (barDiaXMm)", "barDiaXMm"),
                      ("bottom bar diameter Z (barDiaZMm)", "barDiaZMm")]:
        pos(name, p.get(key))
    # Required numerics: null/blank is invalid, never a silent zero
    # (review r3 #2/#5: null offsets/friction/FS crashed or passed).
    for key in NUMERIC_KEYS:
        if key == "centralWeightKn":
            if key in p and safe_number(p[key]) is None:
                e.append(f"{key} must be a number (blank is not zero)")
            continue
        if safe_number(p.get(key)) is None:
            msg = f"{key} must be a number (blank is not zero)"
            if not any(key in x for x in e):
                e.append(msg)
    for key in ("gammaSoilKnM3", "gammaConcreteKnM3"):
        if safe_number(p.get(key)) is not None and float(p[key]) < 0:
            e.append(f"{key} must be >= 0 (negative density is invalid)")
    # Zero density with the corresponding weight ENABLED silently
    # deletes a permanent load and can flip FAIL to PASS (follow-up
    # review #1): density must be > 0 while it is used; disabling
    # the weight is the includeSelfWeight/includeBackfill option.
    # Soil density is also used for the NET overburden adjustment.
    if p.get("includeSelfWeight") is not False \
            and safe_number(p.get("gammaConcreteKnM3")) == 0:
        e.append("gammaConcreteKnM3 must be > 0 while includeSelfWeight "
                 "is enabled (zero density deletes footing weight; "
                 "set includeSelfWeight=false to exclude it)")
    if (p.get("includeBackfill") is not False
            or p.get("pressureBasis") == "NET") \
            and safe_number(p.get("gammaSoilKnM3")) == 0:
        e.append("gammaSoilKnM3 must be > 0 while includeBackfill is "
                 "enabled or pressureBasis is NET (zero density "
                 "deletes backfill/overburden; set "
                 "includeBackfill=false to exclude backfill weight)")
    for key in ("requiredFsSliding", "requiredFsOverturning"):
        if safe_number(p.get(key)) is not None and float(p[key]) <= 0:
            e.append(f"{key} must be a number > 0")
    if e:
        return e  # comparisons below need real numbers; never crash
    if safe_number(p["coverMm"]) is None or float(p["coverMm"]) < 0:
        e.append("cover must be >= 0")
    if p["pedestalBMm"] > p["bMm"]:
        e.append("pedestal B exceeds footing B")
    if p["pedestalLMm"] > p["lMm"]:
        e.append("pedestal L exceeds footing L")
    if abs(p["pedestalOffsetXMm"]) + p["pedestalBMm"] / 2 > p["bMm"] / 2:
        e.append("pedestal offset X puts pedestal outside footing")
    if abs(p["pedestalOffsetZMm"]) + p["pedestalLMm"] / 2 > p["lMm"] / 2:
        e.append("pedestal offset Z puts pedestal outside footing")
    for key in ("effectiveDepthMm", "autoMinMm", "autoMaxMm"):
        if p.get(key) is not None and safe_number(p[key]) is None:
            e.append(f"{key} is not a valid number")
    if e:
        return e
    d_min = (float(p["effectiveDepthMm"]) if p.get("effectiveDepthMm") is not None
             else p["hMm"] - p["coverMm"]
             - max(p["barDiaXMm"], p["barDiaZMm"]) * 1.5)
    if d_min <= 50:
        e.append("effective depth too small (h/cover/bar diameters)")
    if p.get("effectiveDepthMm") is not None and \
            float(p["effectiveDepthMm"]) >= float(p["hMm"]):
        e.append("effectiveDepthMm must be < hMm")
    if p["frictionMu"] < 0:
        e.append("friction coefficient must be >= 0")
    if p["foundingDepthMm"] < 0:
        e.append("founding depth must be >= 0")
    if p.get("loadPointMm") is not None:
        if not isinstance(p["loadPointMm"], dict):
            e.append("loadPointMm must be an object {x,y,z} or null")
        lp = p["loadPointMm"] if isinstance(p["loadPointMm"], dict) else {}
        for k in ("x", "y", "z"):
            if safe_number(lp.get(k)) is None:
                e.append(f"loadPointMm.{k} is missing (give all of x,y,z or none)")
    loads = p.get("loads") if isinstance(p.get("loads"), dict) else {}
    if p.get("loads") is not None and not isinstance(p.get("loads"), dict):
        e.append("loads must be an object of load cases")
    for k, v in loads.items():
        if k not in LOAD_CASES:
            e.append(f"unknown load case {k}")
        if not isinstance(v, dict):
            e.append(f"load case {k} must be an object")
            continue
        for c in COMPS:
            if c in v and v[c] is not None and v[c] != "" \
                    and safe_number(v[c]) is None:
                e.append(f"non-numeric load in {k}.{c}: {v[c]!r}")
    for key in ("effectiveDepthMm", "autoMinMm", "autoMaxMm"):
        if p.get(key) is not None and safe_number(p[key]) is None:
            e.append(f"{key} is not a valid number")
    # Type discipline (review r2 #13): nulls, string booleans such as
    # "false", and non-positive AUTO steps are invalid input, never
    # silently coerced (bool("false") is True; a negative AUTO step
    # hangs the search).
    if p.get("mode") not in ("MANUAL", "AUTO"):
        e.append("mode must be MANUAL or AUTO")
    if p.get("pressureBasis") not in ("GROSS", "NET"):
        e.append("pressureBasis must be GROSS or NET")
    # Invalid AUTO criterion must not silently mean ALL_CHECKS
    # (follow-up review #5): "garbage"/{}/null are invalid input.
    if p.get("autoCriterion") not in ("ALL_CHECKS", "BEARING_ONLY"):
        e.append("autoCriterion must be ALL_CHECKS or BEARING_ONLY, "
                 f"not {p.get('autoCriterion')!r}")
    for key in ("settlementVerificationRef",
                "groundwaterVerificationRef"):
        if key in p and not isinstance(p[key], str):
            e.append(f"{key} must be a text reference, not {p[key]!r}")
    for key in ("clConfirmedDeadType", "allowPartialContact",
                "includeSelfWeight", "includeBackfill", "autoSquareOnly",
                "settlementVerifiedByEngineer",
                "groundwaterVerifiedByEngineer"):
        if key in p and not isinstance(p[key], bool):
            e.append(f"{key} must be true/false, not {p[key]!r}")
    for key in ("autoStepMm", "autoMinMm", "autoMaxMm"):
        if p.get(key) is not None and (safe_number(p[key]) is None
                                       or float(p[key]) <= 0):
            e.append(f"{key} must be a number > 0")
    if (safe_number(p.get("autoMinMm")) is not None
            and safe_number(p.get("autoMaxMm")) is not None
            and float(p["autoMinMm"]) > float(p["autoMaxMm"])):
        e.append("autoMinMm exceeds autoMaxMm")
    if safe_number(p.get("lambdaConcrete")) is None or float(p["lambdaConcrete"]) <= 0:
        e.append("lambdaConcrete must be a number > 0")
    for key in ("gammaSoilKnM3", "gammaConcreteKnM3", "centralWeightKn"):
        if safe_number(p.get(key)) is None:
            e.append(f"{key} must be a number")
    if p.get("loads") is None:
        e.append("loads must be an object of load cases, not null")
    combos = p.get("combinations")
    if combos is not None and not isinstance(combos, list):
        e.append("combinations must be a list of objects")
        combos = []
    for combo in combos or []:
        if not isinstance(combo, dict):
            e.append("each combination must be an object")
            continue
        if combo.get("level") not in ("SLS", "ULS"):
            e.append("each combination needs level SLS or ULS")
        if not combo.get("id"):
            e.append("each combination needs an id")
        if not isinstance(combo.get("factors"), dict):
            e.append("each combination needs a factors object")
            continue
        for name, f in combo["factors"].items():
            if name not in LOAD_CASES:
                e.append(f"unknown load case in combination: {name}")
            if safe_number(f) is None:
                e.append(f"combination factor {name} is not a number: {f!r}")
        for key in ("atBase", "precombined", "includeWeights"):
            if key in combo and not isinstance(combo[key], bool):
                e.append(f"combination {key} must be true/false, "
                         f"not {combo[key]!r}")
    return e


def footing_weight(p, b, l, h):
    return b * l * h * p["gammaConcreteKnM3"]


def backfill_weight(p, b, l, h):
    depth = max(0.0, p["foundingDepthMm"] / 1000.0 - h)
    area = max(0.0, b * l - (p["pedestalBMm"] / 1000.0) * (p["pedestalLMm"] / 1000.0))
    return area * depth * p["gammaSoilKnM3"]


def weights_kn(p, b, l, h, combo):
    """Footing/backfill/central weight, factored by the combination's
    DEAD-load factor (review r2 #4): in 0.6D+W the permanent weight
    also takes 0.6, not 1.0 — otherwise uplift is understated. The
    dead factor is DL's, else CL's; a combination with neither dead
    case adds no permanent weight."""
    if combo is not None and combo.get("includeWeights") is False:
        return 0.0
    w = safe_number(p.get("centralWeightKn")) or 0.0
    if p.get("includeSelfWeight") is not False:
        w += footing_weight(p, b, l, h)
    if p.get("includeBackfill") is not False:
        w += backfill_weight(p, b, l, h)
    if combo is None:
        return w
    factors = combo.get("factors") or {}
    dead = factors.get("DL", factors.get("CL"))
    factor = safe_number(dead)
    return w * factor if factor is not None else w


@dataclass
class BaseLoad:
    n: float
    fx: float
    fy: float
    fz: float
    mx: float
    my: float
    mz: float
    weights_kn: float
    r: list
    ex: float
    ez: float
    h_kn: float


def to_base(v, p, b, l, h, combo=None, include_weights=True) -> BaseLoad:
    """Mbase = M + r x F, Y down. Default r = top of footing at pedestal
    offset; combo atBase/precombined => r = 0 (no second transfer)."""
    at_base = bool(combo and (combo.get("atBase") or combo.get("precombined")))
    if at_base:
        r = [0.0, 0.0, 0.0]
    elif p.get("loadPointMm"):
        r = [float(p["loadPointMm"]["x"]) / 1000.0,
             float(p["loadPointMm"]["y"]) / 1000.0,
             float(p["loadPointMm"]["z"]) / 1000.0]
    else:
        r = [p["pedestalOffsetXMm"] / 1000.0, -h, p["pedestalOffsetZMm"] / 1000.0]
    cx = r[1] * v["fz"] - r[2] * v["fy"]
    cy = r[2] * v["fx"] - r[0] * v["fz"]
    cz = r[0] * v["fy"] - r[1] * v["fx"]
    w = weights_kn(p, b, l, h, combo) if include_weights else 0.0
    n = v["fy"] + w
    mx, my, mz = v["mx"] + cx, v["my"] + cy, v["mz"] + cz
    return BaseLoad(n, v["fx"], v["fy"], v["fz"], mx, my, mz, w, r,
                    mz / n if n > EPS else 0.0,
                    -mx / n if n > EPS else 0.0,
                    math.hypot(v["fx"], v["fz"]))


# ---- compression-only linear soil pressure over a rectangle ----
def _clip_half(poly, a, bx, cz):
    out = []
    for i in range(len(poly)):
        cur, nxt = poly[i], poly[(i + 1) % len(poly)]
        fc = a + bx * cur[0] + cz * cur[1]
        fn = a + bx * nxt[0] + cz * nxt[1]
        if fc >= -1e-12:
            out.append(cur)
        if (fc > 0 > fn) or (fc < 0 < fn):
            t = fc / (fc - fn)
            out.append((cur[0] + t * (nxt[0] - cur[0]),
                        cur[1] + t * (nxt[1] - cur[1])))
    return out


def _poly_area(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1]
               - poly[(i + 1) % len(poly)][0] * poly[i][1]
               for i in range(len(poly))) / 2.0


def _integrate_q(poly, a, bx, cz, l0, lx, lz):
    """Exact integral of plane q times linear lever over polygon."""
    if len(poly) < 3:
        return 0.0
    total = 0.0
    for i in range(1, len(poly) - 1):
        tri = [poly[0], poly[i], poly[i + 1]]
        area = _poly_area(tri)
        if abs(area) < 1e-15:
            continue
        q = [a + bx * x + cz * z for x, z in tri]
        lv = [l0 + lx * x + lz * z for x, z in tri]
        total += area / 12.0 * (sum(q) * sum(lv)
                                + sum(qi * li for qi, li in zip(q, lv)))
    return total


def _corner_label(x, z, b, l):
    sx = ("+X" if x > 0 else "-X") if abs(abs(x) - b / 2) < 1e-9 else ""
    sz = ("+Z" if z > 0 else "-Z") if abs(abs(z) - l / 2) < 1e-9 else ""
    if sx and sz:
        return f"{sx},{sz}"
    if sx:
        return sx + " edge"
    if sz:
        return sz + " edge"
    return "interior"


def solve_pressure(n_kn, mx, mz, b, l) -> dict:
    """q>=0 plane with integral q=N, integral x*q=Mz, integral z*q=-Mx."""
    area = b * l
    if n_kn < -EPS:
        return {"status": "UPLIFT", "supported": True, "n": n_kn, "qmax": None,
                "qmin": None, "contactAreaM2": 0.0, "contactPct": 0.0,
                "partial": True, "corners": None, "plane": None, "polygon": [],
                "reason": f"Net uplift N={n_kn:.3f} kN < 0 — no contact "
                          "pressure; abs(N) is never used."}
    if n_kn <= EPS:
        return {"status": "LIMIT", "supported": True, "n": n_kn, "qmax": None,
                "qmin": None, "contactAreaM2": 0.0, "contactPct": 0.0,
                "partial": True, "corners": None, "plane": None, "polygon": [],
                "reason": "Limit equilibrium N≈0 — no positive contact "
                          "pressure; not a pass."}
    cx, cz = mz / n_kn, -mx / n_kn
    if abs(cx) >= b / 2 - 1e-12 or abs(cz) >= l / 2 - 1e-12:
        return {"status": "OVERTURNING", "supported": True, "n": n_kn,
                "qmax": None, "qmin": 0.0, "contactAreaM2": 0.0,
                "contactPct": 0.0, "partial": True, "corners": None,
                "plane": None, "polygon": [], "centroid": {"x": cx, "z": cz},
                "reason": f"Resultant at/outside footing edge (ex={cx:.3f} m, "
                          f"ez={cz:.3f} m) — no finite distributed pressure "
                          "equilibrates it; overturning."}
    rect = [(-b / 2, -l / 2), (b / 2, -l / 2), (b / 2, l / 2), (-b / 2, l / 2)]

    def resid(u):
        poly = _clip_half(rect, u[0], u[1], u[2])
        return [_integrate_q(poly, u[0], u[1], u[2], 1, 0, 0) - n_kn,
                _integrate_q(poly, u[0], u[1], u[2], 0, 1, 0) - mz,
                _integrate_q(poly, u[0], u[1], u[2], 0, 0, 1) + mx]

    u = [n_kn / area, 12 * mz / (l * b**3), -12 * mx / (b * l**3)]
    f = resid(u)
    norm = math.hypot(*f)
    tol = 1e-9 * max(1.0, n_kn, abs(mx), abs(mz))
    for _ in range(80):
        if norm <= tol:
            break
        jac = [[0.0] * 3 for _ in range(3)]
        for j in range(3):
            step = max(abs(u[j]), 1.0) * 1e-6
            u2 = list(u)
            u2[j] += step
            f2 = resid(u2)
            for i in range(3):
                jac[i][j] = (f2[i] - f[i]) / step
        m = [jac[i] + [-f[i]] for i in range(3)]
        singular = False
        for col in range(3):
            piv = max(range(col, 3), key=lambda r2: abs(m[r2][col]))
            if abs(m[piv][col]) < 1e-14:
                singular = True
                break
            m[col], m[piv] = m[piv], m[col]
            for r2 in range(3):
                if r2 == col:
                    continue
                k = m[r2][col] / m[col][col]
                for c2 in range(col, 4):
                    m[r2][c2] -= k * m[col][c2]
        if singular:
            break
        d = [m[i][3] / m[i][i] for i in range(3)]
        t, improved = 1.0, False
        for _ls in range(40):
            u2 = [u[i] + t * d[i] for i in range(3)]
            f2 = resid(u2)
            n2 = math.hypot(*f2)
            if math.isfinite(n2) and n2 < norm:
                u, f, norm, improved = u2, f2, n2, True
                break
            t /= 2
        if not improved:
            break
    if norm > max(tol, 1e-6 * max(1.0, n_kn)):
        return {"status": "NOT_VERIFIED", "supported": False, "n": n_kn,
                "qmax": None, "qmin": None, "contactAreaM2": None,
                "contactPct": None, "partial": True, "corners": None,
                "plane": None, "polygon": [], "centroid": {"x": cx, "z": cz},
                "residual": norm,
                "reason": "Compression-only pressure solver did not converge; "
                          "pressure NOT VERIFIED, not invented."}
    a, bx, cz2 = u
    poly = _clip_half(rect, a, bx, cz2)
    contact = abs(_poly_area(poly))

    def q_at(x, z):
        return a + bx * x + cz2 * z

    corners = {"+X,+Z": max(0.0, q_at(b / 2, l / 2)),
               "+X,-Z": max(0.0, q_at(b / 2, -l / 2)),
               "-X,+Z": max(0.0, q_at(-b / 2, l / 2)),
               "-X,-Z": max(0.0, q_at(-b / 2, -l / 2))}
    ta, tbx, tcz = n_kn / area, 12 * mz / (l * b**3), -12 * mx / (b * l**3)
    trial = {k: ta + tbx * x + tcz * z for k, (x, z) in
             {"+X,+Z": (b / 2, l / 2), "+X,-Z": (b / 2, -l / 2),
              "-X,+Z": (-b / 2, l / 2), "-X,-Z": (-b / 2, -l / 2)}.items()}
    qmax, max_pts = -math.inf, []
    for pt in poly:
        q = q_at(*pt)
        if q > qmax + 1e-9:
            qmax, max_pts = q, [pt]
        elif abs(q - qmax) <= 1e-9:
            max_pts.append(pt)
    qmax_at = _corner_label(*max_pts[0], b, l) if max_pts else None
    if abs(bx) < 1e-12 and abs(cz2) < 1e-12:
        qmax_at = "uniform"
    if len(max_pts) > 1:
        if all(abs(pt[0] - b / 2) < 1e-9 for pt in max_pts):
            qmax_at = "+X edge"
        elif all(abs(pt[0] + b / 2) < 1e-9 for pt in max_pts):
            qmax_at = "-X edge"
        elif all(abs(pt[1] - l / 2) < 1e-9 for pt in max_pts):
            qmax_at = "+Z edge"
        elif all(abs(pt[1] + l / 2) < 1e-9 for pt in max_pts):
            qmax_at = "-Z edge"
    int_q = _integrate_q(poly, a, bx, cz2, 1, 0, 0)
    return {"status": "PARTIAL" if contact < area - 1e-9 else "FULL",
            "supported": True, "n": n_kn, "qmax": qmax,
            "qmin": min(corners.values()), "trialQmin": min(trial.values()),
            "corners": corners, "trialCorners": trial, "qmaxAt": qmax_at,
            "contactAreaM2": contact, "contactPct": 100 * contact / area,
            "partial": contact < area - 1e-9,
            "plane": {"a": a, "bx": bx, "cz": cz2}, "polygon": poly,
            "centroid": {"x": _integrate_q(poly, a, bx, cz2, 0, 1, 0) / int_q,
                         "z": _integrate_q(poly, a, bx, cz2, 0, 0, 1) / int_q},
            "equilibrium": {"n": int_q,
                            "mx": -_integrate_q(poly, a, bx, cz2, 0, 0, 1),
                            "mz": _integrate_q(poly, a, bx, cz2, 0, 1, 0),
                            "residual": norm},
            "reason": "Partial contact solved compression-only "
                      "(equilibrium enforced)." if contact < area - 1e-9
                      else "Full contact."}


def soil_pressure(p_kn, ex, ez, b, l):
    """Back-compat (qmax, qmin, partial, supported)."""
    s = solve_pressure(p_kn, -ez * p_kn, ex * p_kn, b, l)
    if not s["supported"]:
        return math.nan, math.nan, True, False
    if s["qmax"] is None:
        return (math.inf if s["status"] == "OVERTURNING" else 0.0,
                s["qmin"] or 0.0, True, True)
    return s["qmax"], s["qmin"], s["partial"], True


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
    mode: str = "MANUAL"
    input_size: dict = field(default_factory=dict)
    combination_results: list = field(default_factory=list)
    # verdict of the checks this engine actually computed, kept separate
    # from `overall` so a computed PASS is never read as complete when
    # settlement/groundwater were not performed
    computed_overall: str = ""
    not_performed: list = field(default_factory=list)

    def as_dict(self):
        return {"overall": self.overall,
                "computedChecksOverall": self.computed_overall,
                "notPerformed": self.not_performed, "mode": self.mode,
                "bMm": self.b_mm, "lMm": self.l_mm, "hMm": self.h_mm,
                "inputSize": self.input_size, "preliminary": self.preliminary,
                "checks": [c.as_dict() for c in self.checks],
                "reinforcement": self.reinforcement,
                "combinationResults": self.combination_results,
                "trials": self.trials,
                "combinationsUsed": self.combinations_used, "notes": self.notes}


def flexure_capacity(width_mm, d_mm, fc_mpa, fy_mpa, as_mm2, phi=None,
                     mu_kn_m=None):
    """Strip capacity with GIVEN steel; rectangular stress block 0.85 f'c."""
    beta1 = 0.85 if fc_mpa <= 28 else max(0.65, 0.85 - 0.05 * (fc_mpa - 28) / 7)
    # Strain compatibility (review r3 #7): steel stress is NOT fy
    # until yield strain is reached. Es = 200000 MPa assumed
    # (ACI 318-19 §20.2.2.2 permits 200 GPa). Solve
    # 0.85 f'c b beta1 c = As * min(fy, Es*0.003*(d-c)/c) for c.
    es_mpa = 200000.0
    def _resid(c):
        fs = min(fy_mpa, es_mpa * 0.003 * (d_mm - c) / c) if c > 0 else fy_mpa
        return 0.85 * fc_mpa * width_mm * beta1 * c - as_mm2 * fs
    lo, hi = 1e-9, max(d_mm * 10.0, 1.0)
    for _ in range(200):
        mid = (lo + hi) / 2
        if _resid(mid) < 0:
            lo = mid
        else:
            hi = mid
    c = (lo + hi) / 2
    a = beta1 * c
    et = 0.003 * (d_mm - c) / c
    fs = min(fy_mpa, es_mpa * et)
    phi_code = 0.9 if et >= 0.005 else (0.65 if et <= 0.002
                                        else 0.65 + (et - 0.002) * (0.25 / 0.003))
    phi_used = phi_code if phi is None else phi
    mn = as_mm2 * fs * (d_mm - a / 2) / 1e6
    return {"aMm": a, "cMm": c, "beta1": beta1, "epsilonT": et,
            "fsMpa": fs, "esMpa": es_mpa,
            "phi": phi_used, "phiCode": phi_code, "mnKnM": mn,
            "phiMnKnM": phi_used * mn,
            "utilization": (mu_kn_m / (phi_used * mn)) if mu_kn_m is not None else None}


def design_flexure(p, mu, width_mm, d_mm, h_mm, cantilever_mm, direction,
                   dia_mm):
    """Design bottom steel using ONLY the specified bar diameter.

    barDiaXMm/barDiaZMm are the footing BOTTOM (mat) bar diameters in
    the X/Z directions — not pedestal bars. The engine must provide
    that diameter or fail explicitly; it never silently substitutes a
    different diameter (owner review 2026-12-12)."""
    phi = 0.9
    rn = mu * 1e6 / (phi * width_mm * d_mm * d_mm)
    disc = 1 - 2 * rn / (0.85 * p["fcMpa"])
    as_flex = math.inf if disc < 0 else (
        (0.85 * p["fcMpa"] / p["fyMpa"]) * (1 - math.sqrt(disc)) * width_mm * d_mm)
    # ACI 318-19 §24.4.3.2: rho_min = 0.0018*420/fy, not less than
    # 0.0014 (external review 2026-12-14; fy=410 -> 0.001844, ~2.4%
    # above the old fixed 0.0018).
    rho_min = max(0.0014, 0.0018 * 420.0 / p["fyMpa"])
    as_min = rho_min * width_mm * h_mm
    as_req = max(as_flex, as_min)
    dia = float(dia_mm)
    area = math.pi * dia * dia / 4
    count = max(2, math.ceil(as_req / area)) if math.isfinite(as_req) else 2
    count = max(count, math.ceil((width_mm - 2 * p["coverMm"]) / 450.0) + 1)
    # phi is NOT fixed at 0.9 (review r2 #6): re-evaluate the PROVIDED
    # steel with epsilon_t-dependent phi and add bars until
    # phi*Mn >= Mu (or spacing forbids more bars -> FAIL below).
    cap = None
    for _ in range(500):
        cap = flexure_capacity(width_mm, d_mm, p["fcMpa"], p["fyMpa"],
                               count * area, mu_kn_m=mu)
        spacing_try = ((width_mm - 2 * p["coverMm"] - dia) / (count - 1)
                       if count > 1 else width_mm)
        if cap["phiMnKnM"] >= mu or not math.isfinite(as_flex):
            break
        if spacing_try < max(75.0, 1.5 * dia):
            break
        count += 1
    spacing = ((width_mm - 2 * p["coverMm"] - dia) / (count - 1)
               if count > 1 else width_mm)
    # ACI 318-19 §25.4.2.3: cb is the SMALLER of cover to bar centre
    # and half the centre-to-centre spacing (external review
    # 2026-12-14: spacing-governed cb was ignored, understating ld).
    cb = min(p["coverMm"] + dia / 2, spacing / 2)
    # ACI 318-19 §25.4.2 simplified ld, incl. the bar-size factor
    # psi_s = 0.8 for db <= 19 mm, 1.0 above (owner review 2026-12-12:
    # omitting psi_s overstated ld for Ø16 as 446 mm instead of ~357 mm).
    # psi_t = psi_e = 1 (bottom, uncoated bars), Ktr = 0, (cb+Ktr)/db
    # capped at 2.5, and ld not less than 300 mm.
    psi_s = 0.8 if dia <= 19.0 else 1.0
    ld = max(300.0, psi_s * p["fyMpa"]
             / (1.1 * p["lambdaConcrete"] * math.sqrt(p["fcMpa"]))
             * dia / min(2.5, cb / dia))
    spacing_ok = spacing >= max(75.0, 1.5 * dia)
    cap_ok = cap is not None and cap["phiMnKnM"] >= mu
    ok = (math.isfinite(as_flex) and count * area >= as_req
          and spacing_ok and cap_ok)
    note = ("Minimum steel governs." if as_min > as_flex
            else "Flexural steel governs.")
    if not cap_ok and math.isfinite(as_flex):
        note += (f" Provided steel capacity phi*Mn="
                 f"{cap['phiMnKnM']:.0f} kN·m (phi={cap['phi']:.2f} from "
                 f"epsilon_t={cap['epsilonT']:.4f}) is below Mu — "
                 "increase thickness/plan.")
    if not spacing_ok:
        note += (f" Specified Ø{dia:.0f} bars at {spacing:.0f} mm violate "
                 f"minimum spacing {max(75.0, 1.5 * dia):.0f} mm — increase "
                 "thickness/plan or specify a larger bar diameter; no "
                 "diameter was substituted.")
    return {"direction": direction, "face": "BOTTOM",
            "asRequiredMm2": as_req, "asProvidedMm2": count * area,
            "barDiaMm": dia, "barCount": count, "spacingMm": spacing,
            "developmentLengthMm": ld, "psiS": psi_s, "cbMm": cb,
            "rhoMin": rho_min,
            "availableLengthMm": cantilever_mm - p["coverMm"],
            "phi": cap["phi"] if cap else None,
            "epsilonT": cap["epsilonT"] if cap else None,
            "phiMnKnM": cap["phiMnKnM"] if cap else None,
            "status": PASS if ok else FAIL, "note": note}


def evaluate(p, b_mm, l_mm, h_mm, combos, trials=None, missing=None,
             gaps_core=None) -> Result:
    b, l, h = b_mm / 1000, l_mm / 1000, h_mm / 1000
    checks: list[Check] = []
    notes: list[str] = []
    missing = missing or []
    gaps_core = gaps_core or []
    complete, incomplete = [], []
    for c in combos:
        bad = combo_missing(c, missing)
        (incomplete if bad else complete).append((c, bad) if bad else c)
    sls = [c for c in complete if c["level"] == "SLS"]
    uls = [c for c in complete if c["level"] == "ULS"]

    # Coverage (review r2 #1): EVERY non-zero load case — DL/CL/LL/LR
    # included, not only the ambiguous ones — must appear with a
    # NON-ZERO factor in some combination. A zero factor is not
    # coverage; a dropped LL must never leave a PASS.
    # Coverage is per LEVEL (review r3 #1): SLS inclusion does not
    # cover ULS or vice versa.
    covered = {lvl: {k for c in combos if c.get("level") == lvl
                     for k, f in c["factors"].items() if safe_number(f)}
               for lvl in ("SLS", "ULS")}
    uncovered = [f"{c} ({lvl})" for c in LOAD_CASES
                 if not is_zero(load_vec(p, c))
                 for lvl in ("SLS", "ULS") if c not in covered[lvl]]
    cl_issue = not is_zero(load_vec(p, "CL")) and not p["clConfirmedDeadType"]
    if uncovered:
        checks.append(Check("coverage", "Load combination coverage", NOT_VERIFIED,
                            reason=f"Non-zero {', '.join(uncovered)} not covered "
                                   "at that level by any combination; "
                                   "meaning/concurrency not assumed. Add "
                                   "explicit SLS and ULS combinations."))
    elif cl_issue:
        checks.append(Check("coverage", "Load combination coverage", NOT_VERIFIED,
                            reason="CL is non-zero but not confirmed as dead-type; "
                                   "default factors treat it as dead-type only "
                                   "under that assumption."))
    else:
        checks.append(Check("coverage", "Load combination coverage", PASS,
                            reason="All non-zero cases covered at both SLS and ULS levels."))
    if incomplete or gaps_core:
        parts = []
        if incomplete:
            parts.append("Combinations not evaluated (missing input, blank ≠ zero): "
                         + "; ".join(f"{c['id']} [{', '.join(bad)}]"
                                     for c, bad in incomplete))
        if gaps_core:
            parts.append("Missing core fields assumed for indicative numbers "
                         "only: " + ", ".join(gaps_core))
        checks.append(Check("inputCompleteness", "Input completeness",
                            NOT_VERIFIED, reason=" ".join(parts)))
    if not sls or not uls:
        checks.append(Check("combos", "SLS/ULS combinations present", NOT_VERIFIED,
                            reason="Both SLS and ULS combinations are required "
                                   f"({len(sls)} SLS, {len(uls)} ULS evaluated)."))

    combination_results = []
    overburden = p["gammaSoilKnM3"] * (p["foundingDepthMm"] / 1000.0)
    worst_qmax, worst_qcombo, worst_qmin = -math.inf, "", math.inf
    bearing_blocked = None
    partial_seen = uplift_seen = limit_seen = overturn_seen = False
    min_fs_slide, slide_combo, any_horizontal = math.inf, "", False
    min_fs_over, over_combo = math.inf, ""
    torsion_seen, min_n = False, math.inf
    for c in sls:
        base = to_base(combine(p, c), p, b, l, h, c, True)
        s = solve_pressure(base.n, base.mx, base.mz, b, l)
        adj = overburden if p["pressureBasis"] == "NET" else 0.0
        combination_results.append({
            "id": c["id"], "level": "SLS",
            "atBase": bool(c.get("atBase") or c.get("precombined")),
            "fx": base.fx, "fy": base.fy, "fz": base.fz, "mx": base.mx,
            "my": base.my, "mz": base.mz, "weightsKn": base.weights_kn,
            "n": base.n, "ex": base.ex, "ez": base.ez, "hKn": base.h_kn,
            "slidingResistanceKn": p["frictionMu"] * base.n if base.n > 0 else 0.0,
            "fsSliding": (p["frictionMu"] * base.n / base.h_kn
                          if base.h_kn > EPS and base.n > 0
                          else (0.0 if base.h_kn > EPS else None)),
            "pressure": s})
        min_n = min(min_n, base.n)
        torsion_seen |= abs(base.my) > 1e-6
        uplift_seen |= s["status"] == "UPLIFT"
        limit_seen |= s["status"] == "LIMIT"
        overturn_seen |= s["status"] == "OVERTURNING"
        partial_seen |= bool(s["partial"]) and base.n > EPS
        if s["qmax"] is not None and s["supported"]:
            if s["qmax"] - adj > worst_qmax:
                worst_qmax, worst_qcombo = s["qmax"] - adj, c["id"]
            worst_qmin = min(worst_qmin, s["qmin"] - adj)
        elif bearing_blocked is None:
            bearing_blocked = f"{c['id']}: {s['reason']}"
        if base.h_kn > EPS:
            any_horizontal = True
            fs = p["frictionMu"] * base.n / base.h_kn if base.n > 0 else 0.0
            if fs < min_fs_slide:
                min_fs_slide, slide_combo = fs, c["id"]
        if base.n > EPS:
            # Biaxial resultant FS (external review 2026-12-14): the
            # old worst-axis (D/2)/|e| overstates safety when ex and
            # ez act together. FS = distance from centre to the
            # footing edge along the resultant eccentricity direction,
            # divided by |e|.
            e_mag = math.hypot(base.ex, base.ez)
            if e_mag > EPS:
                ux, uz = abs(base.ex) / e_mag, abs(base.ez) / e_mag
                edge = min((b / 2) / ux if ux > EPS else math.inf,
                           (l / 2) / uz if uz > EPS else math.inf)
                fs = edge / e_mag
                if fs < min_fs_over:
                    min_fs_over, over_combo = fs, c["id"]

    if bearing_blocked:
        checks.append(Check("bearing", f"Soil bearing ({p['pressureBasis']})",
                            NOT_VERIFIED,
                            None if worst_qmax == -math.inf else worst_qmax,
                            p["qaKpa"], "kPa", worst_qcombo,
                            f"No bearing pass issued: {bearing_blocked}"))
    elif worst_qmax == -math.inf:
        checks.append(Check("bearing", "Soil bearing", NOT_VERIFIED,
                            capacity=p["qaKpa"], unit="kPa",
                            reason="No SLS combination evaluated."))
    else:
        checks.append(Check("bearing", f"Soil bearing ({p['pressureBasis']})",
                            PASS if worst_qmax <= p["qaKpa"] else FAIL,
                            worst_qmax, p["qaKpa"], "kPa", worst_qcombo,
                            (f"Net pressure = gross − γ·Df ({overburden:.1f} kPa)."
                             if p["pressureBasis"] == "NET" else
                             "Gross pressure incl. weights per combination settings.")
                            + (" Partial contact solved compression-only; see "
                               "combination results." if partial_seen else "")))

    if uplift_seen:
        checks.append(Check("uplift", "Uplift / contact", FAIL, min_n, 0.0, "kN",
                            reason="Net uplift (N < 0) in an SLS combination — "
                                   "FAIL; no positive pressure from abs(N), no "
                                   "friction sliding pass without contact."))
    elif limit_seen:
        checks.append(Check("uplift", "Uplift / contact", FAIL, 0.0, 0.0, "kN",
                            reason="Limit equilibrium N≈0 in an SLS combination "
                                   "— explicitly not a pass."))
    elif overturn_seen:
        checks.append(Check("uplift", "Uplift / contact", FAIL,
                            reason="Resultant at/outside footing edge — "
                                   "overturning, no finite contact pressure."))
    elif partial_seen and not p["allowPartialContact"]:
        checks.append(Check("uplift", "Uplift / contact", FAIL, 0.0, 0.0, "kPa",
                            reason="Partial contact (resultant outside kern / "
                                   "corner lift-off) and partial contact not "
                                   "allowed. qmax itself is solved compression-only."))
    elif partial_seen:
        checks.append(Check("uplift", "Uplift / contact", PASS, 0.0, 0.0, "kPa",
                            reason="Partial contact explicitly allowed; "
                                   "compression-only qmax used."))
    elif not sls:
        checks.append(Check("uplift", "Uplift / contact", NOT_VERIFIED,
                            reason="No SLS combination evaluated."))
    else:
        checks.append(Check("uplift", "Uplift / contact", PASS, worst_qmin, 0.0,
                            "kPa", reason="Full contact, qmin ≥ 0."))

    if not any_horizontal:
        checks.append(Check("sliding", "Sliding", NA,
                            reason="Zero horizontal demand in all evaluated "
                                   "SLS combinations."))
    else:
        checks.append(Check("sliding", "Sliding",
                            PASS if min_fs_slide >= p["requiredFsSliding"] else FAIL,
                            min_fs_slide, p["requiredFsSliding"], "FS", slide_combo,
                            f"FS = R/H = μ·N/H, μ={p['frictionMu']} (passive "
                            "pressure / shear key ignored; N≤0 gives FS=0)."))
    if min_fs_over == math.inf:
        checks.append(Check("overturning", "Overturning", NA,
                            reason="No eccentricity in evaluated SLS combinations."))
    else:
        checks.append(Check("overturning", "Overturning",
                            PASS if min_fs_over >= p["requiredFsOverturning"] else FAIL,
                            min_fs_over, p["requiredFsOverturning"], "FS",
                            over_combo, "FS = edge distance along the biaxial "
                            "resultant eccentricity direction / |e| "
                            "(uniaxial case reduces to (D/2)/|e|)."))
    if torsion_seen:
        checks.append(Check("torsion", "Torsion My", NOT_VERIFIED,
                            reason="Non-zero My at base is recorded in "
                                   "combination results but torsional resistance "
                                   "is not verified by this engine."))

    # RC demand: envelope over ALL evaluated ULS combinations, net pressure
    # from factored external load, compression-only plane integrated exactly.
    if p.get("effectiveDepthMm") is not None:
        d_x = d_z = float(p["effectiveDepthMm"])
    else:
        d_x = h_mm - p["coverMm"] - p["barDiaXMm"] / 2
        d_z = h_mm - p["coverMm"] - p["barDiaXMm"] - p["barDiaZMm"] / 2
    d_avg = (d_x + d_z) / 2
    reinf: list[dict] = []
    uls_rows = []
    for c in uls:
        base = to_base(combine(p, c), p, b, l, h, c, False)
        s = solve_pressure(base.n, base.mx, base.mz, b, l)
        combination_results.append({
            "id": c["id"], "level": "ULS",
            "atBase": bool(c.get("atBase") or c.get("precombined")),
            "fx": base.fx, "fy": base.fy, "fz": base.fz, "mx": base.mx,
            "my": base.my, "mz": base.mz, "weightsKn": 0.0, "n": base.n,
            "ex": base.ex, "ez": base.ez, "hKn": base.h_kn, "pressure": s})
        uls_rows.append((c, base, s))
    rc_rows = [(c, base, s) for c, base, s in uls_rows
               if base.n > EPS and s["supported"] and s["plane"]]
    # ULS envelope honesty (review r2 #2/#3): a ULS combination that
    # cannot be evaluated (uplift / overturning / solver failure) is
    # never silently dropped from the RC envelope, and torsion My is
    # checked at ULS too, not only SLS.
    uls_bad = [(c, base, s) for c, base, s in uls_rows
               if not (base.n > EPS and s["supported"] and s["plane"])]
    if uls_bad:
        hard = [x for x in uls_bad
                if x[2]["status"] in ("UPLIFT", "OVERTURNING")]
        checks.append(Check(
            "ulsEnvelope", "ULS combination envelope",
            FAIL if hard else NOT_VERIFIED,
            reason="ULS combination(s) not evaluable for RC design and "
                   "NOT dropped from the envelope: "
                   + "; ".join(f"{c['id']} [{s['status']}, "
                               f"N={base.n:.1f} kN]" for c, base, s in uls_bad)
                   + ". Anchorage/top steel or a larger footing is "
                     "required; concrete checks on the remaining "
                     "combinations alone are not a PASS."))
    if not torsion_seen and any(abs(base.my) > 1e-6
                                for _c, base, _s in uls_rows):
        checks.append(Check("torsion", "Torsion My", NOT_VERIFIED,
                            reason="Non-zero My at base in a ULS "
                                   "combination; torsional resistance "
                                   "is not verified by this engine."))
    if not rc_rows:
        why = ("No ULS combination evaluated." if not uls else
               "No ULS combination with positive factored axial load and a "
               "supported pressure solution.")
        for cid, title in [("shearX", "One-way shear X"), ("shearZ", "One-way shear Z"),
                           ("punching", "Punching shear"), ("flexureX", "Flexure X"),
                           ("flexureZ", "Flexure Z")]:
            checks.append(Check(cid, title, NOT_VERIFIED, reason=why))
    else:
        ped_b, ped_l = p["pedestalBMm"] / 1000, p["pedestalLMm"] / 1000
        ox, oz = p["pedestalOffsetXMm"] / 1000, p["pedestalOffsetZMm"] / 1000

        def clip_rect(poly, x0, x1, z0, z1):
            return _clip_half(_clip_half(_clip_half(_clip_half(
                poly, x1, -1, 0), -x0, 1, 0), z1, 0, -1), -z0, 0, 1)

        # Flexure first: the PROVIDED bars fix the real effective depths,
        # and one-way shear (rho_w) must use that final steel, not the
        # input bar diameters. Iterate design <-> depths until stable
        # (X bars are the bottom layer, Z bars rest on them).
        flex: dict[bool, dict] = {}
        for _pass in range(6):
            changed = False
            for dir_x in (True, False):
                d_mm = d_x if dir_x else d_z
                width_mm = l_mm if dir_x else b_mm
                worst_mu, worst_combo = -1.0, ""
                for c, _base, s in rc_rows:
                    a, bx, cz = s["plane"]["a"], s["plane"]["bx"], s["plane"]["cz"]
                    if dir_x:
                        xf, xf2 = ox + ped_b / 2, ox - ped_b / 2
                        mu = max(_integrate_q(clip_rect(s["polygon"], xf, b / 2, -l / 2, l / 2), a, bx, cz, -xf, 1, 0),
                                 _integrate_q(clip_rect(s["polygon"], -b / 2, xf2, -l / 2, l / 2), a, bx, cz, xf2, -1, 0))
                    else:
                        zf, zf2 = oz + ped_l / 2, oz - ped_l / 2
                        mu = max(_integrate_q(clip_rect(s["polygon"], -b / 2, b / 2, zf, l / 2), a, bx, cz, -zf, 0, 1),
                                 _integrate_q(clip_rect(s["polygon"], -b / 2, b / 2, -l / 2, zf2), a, bx, cz, zf2, 0, -1))
                    if mu > worst_mu:
                        worst_mu, worst_combo = mu, c["id"]
                cantilever = ((b_mm - p["pedestalBMm"]) if dir_x
                              else (l_mm - p["pedestalLMm"])) / 2 - abs(
                                  p["pedestalOffsetXMm"] if dir_x
                                  else p["pedestalOffsetZMm"])
                r = design_flexure(p, worst_mu, width_mm, d_mm, h_mm,
                                   cantilever, "X" if dir_x else "Z",
                                   p["barDiaXMm"] if dir_x else p["barDiaZMm"])
                r["muKnM"], r["combination"] = worst_mu, worst_combo
                flex[dir_x] = r
            if p.get("effectiveDepthMm") is None:
                dia_x = flex[True]["barDiaMm"] or p["barDiaXMm"]
                dia_z = flex[False]["barDiaMm"] or p["barDiaZMm"]
                new_dx = h_mm - p["coverMm"] - dia_x / 2
                new_dz = h_mm - p["coverMm"] - dia_x - dia_z / 2
                if abs(new_dx - d_x) > 1e-9 or abs(new_dz - d_z) > 1e-9:
                    d_x, d_z, changed = new_dx, new_dz, True
            if not changed:
                break
        d_avg = (d_x + d_z) / 2
        for dir_x in (True, False):
            r = flex[dir_x]
            r["effectiveDepthMm"] = d_x if dir_x else d_z
            reinf.append(r)

        # One-way shear, ACI 318-19 Table 22.5.5.1(c): NO shear
        # reinforcement is provided, so Vc depends on rho_w of the final
        # longitudinal steel: Vc = 0.66*lambda_s*lambda*rho_w^(1/3)*
        # sqrt(f'c)*bw*d <= 0.42*lambda*sqrt(f'c)*bw*d, with the size
        # factor lambda_s = sqrt(2/(1+d/250)) <= 1 per 22.5.5.1.3
        # (d in mm). 13.2.6.2 PERMITS neglecting lambda_s for one-way
        # shallow foundations / two-way isolated footings, but this
        # engine applies it anyway (conservative; owner review
        # 2026-12-12). The 0.17 coefficient is only for members WITH
        # minimum shear reinforcement and must not be used here.
        # Axial-load term Nu/(6Ag) is ignored (conservative for a
        # footing checked on net pressure).
        sqrt_fc = min(math.sqrt(p["fcMpa"]), 8.3)  # 22.5.3.1 cap
        for dir_x in (True, False):
            d_mm = d_x if dir_x else d_z
            d_m = d_mm / 1000
            width_mm = l_mm if dir_x else b_mm
            rho_w = flex[dir_x]["asProvidedMm2"] / (width_mm * d_mm)
            lambda_s = min(1.0, math.sqrt(2.0 / (1.0 + d_mm / 250.0)))
            vc = (min(0.66 * lambda_s * rho_w ** (1.0 / 3.0), 0.42)
                  * p["lambdaConcrete"] * sqrt_fc * width_mm * d_mm / 1000.0)
            phi_vc = 0.75 * vc
            worst_vu, worst_combo = -1.0, ""
            for c, _base, s in rc_rows:
                a, bx, cz = s["plane"]["a"], s["plane"]["bx"], s["plane"]["cz"]
                if dir_x:
                    x1, x2 = ox + ped_b / 2 + d_m, ox - ped_b / 2 - d_m
                    vu = max(_integrate_q(clip_rect(s["polygon"], x1, b / 2, -l / 2, l / 2), a, bx, cz, 1, 0, 0) if x1 < b / 2 else 0.0,
                             _integrate_q(clip_rect(s["polygon"], -b / 2, x2, -l / 2, l / 2), a, bx, cz, 1, 0, 0) if x2 > -b / 2 else 0.0)
                else:
                    z1, z2 = oz + ped_l / 2 + d_m, oz - ped_l / 2 - d_m
                    vu = max(_integrate_q(clip_rect(s["polygon"], -b / 2, b / 2, z1, l / 2), a, bx, cz, 1, 0, 0) if z1 < l / 2 else 0.0,
                             _integrate_q(clip_rect(s["polygon"], -b / 2, b / 2, -l / 2, z2), a, bx, cz, 1, 0, 0) if z2 > -l / 2 else 0.0)
                if vu > worst_vu:
                    worst_vu, worst_combo = vu, c["id"]
            checks.append(Check("shearX" if dir_x else "shearZ",
                                f"One-way shear {'X' if dir_x else 'Z'}",
                                PASS if worst_vu <= phi_vc else FAIL,
                                worst_vu, phi_vc, "kN", worst_combo,
                                "ACI 318-19 Table 22.5.5.1(c), no shear "
                                "reinforcement: φVc=0.75·0.66·λs·λ·ρw^(1/3)"
                                f"·√f'c·bw·d, λs={lambda_s:.3f} "
                                "(22.5.5.1.3; 13.2.6.2 permits neglecting "
                                f"it for shallow foundations — applied "
                                f"conservatively), ρw={rho_w:.5f} "
                                f"from final {flex[dir_x]['barCount']}Ø"
                                f"{flex[dir_x]['barDiaMm']:.0f}, section at "
                                f"d={d_mm:.0f} mm from face; demand enveloped "
                                "over ULS combinations, compression-only "
                                "pressure."))

        b1, b2 = p["pedestalBMm"] + d_avg, p["pedestalLMm"] + d_avg
        bo = 2 * (b1 + b2)
        beta = (max(p["pedestalBMm"], p["pedestalLMm"])
                / min(p["pedestalBMm"], p["pedestalLMm"]))
        # Punching, ACI 318-19 Table 22.6.5.2: every vc expression
        # carries lambda_s (22.5.5.1.3, d = mean effective depth).
        # 13.2.6.2 permits neglecting it for two-way isolated
        # footings; applied anyway, conservatively (owner review
        # 2026-12-12).
        lambda_s_p = min(1.0, math.sqrt(2.0 / (1.0 + d_avg / 250.0)))
        vc = (min(0.33, min(0.17 * (1 + 2 / beta),
                            0.083 * (40.0 * d_avg / bo + 2)))
              * lambda_s_p * p["lambdaConcrete"] * math.sqrt(p["fcMpa"]))
        phi_vc_stress = 0.75 * vc
        crit_outside = (abs(ox) + b1 / 2000 > b / 2 + 1e-9
                        or abs(oz) + b2 / 2000 > l / 2 + 1e-9)
        worst_v, worst_combo, worst_vu_p = -1.0, "", 0.0
        for c, base, s in rc_rows:
            a, bx, cz = s["plane"]["a"], s["plane"]["bx"], s["plane"]["cz"]
            crit = clip_rect(s["polygon"], ox - b1 / 2000, ox + b1 / 2000,
                             oz - b2 / 2000, oz + b2 / 2000)
            inside = _integrate_q(crit, a, bx, cz, 1, 0, 0)
            # Soil reaction inside the perimeter carries a MOMENT too
            # (review r3 #6): subtract force AND moment equilibrium.
            mz_inside = _integrate_q(crit, a, bx, cz, 0, 1, 0)
            mx_inside = -_integrate_q(crit, a, bx, cz, 0, 0, 1)
            vu_p = max(0.0, base.n - inside)
            gam_vz = 1 - 1.0 / (1.0 + (2.0 / 3.0) * math.sqrt(b1 / b2))
            jz = d_avg * b1**3 / 6 + b2 * d_avg**3 / 6 + d_avg * b2 * (b1 / 2) ** 2 * 2
            gam_vx = 1 - 1.0 / (1.0 + (2.0 / 3.0) * math.sqrt(b2 / b1))
            jx = d_avg * b2**3 / 6 + b1 * d_avg**3 / 6 + d_avg * b1 * (b2 / 2) ** 2 * 2
            # Unbalanced moment about the PEDESTAL centre, not the
            # footing centre (review r2 #5): Mz,ped = Mz - ox*N,
            # Mx,ped = Mx + oz*N.
            mz_ped = (base.mz - mz_inside) - ox * (base.n - inside)
            mx_ped = (base.mx - mx_inside) + oz * (base.n - inside)
            v = (vu_p * 1000 / (bo * d_avg)
                 + gam_vz * abs(mz_ped) * 1e6 * (b1 / 2) / jz
                 + gam_vx * abs(mx_ped) * 1e6 * (b2 / 2) / jx)
            if v > worst_v:
                worst_v, worst_combo, worst_vu_p = v, c["id"], vu_p
        checks.append(Check("punching", "Punching shear (incl. unbalanced moment)",
                            NOT_VERIFIED if crit_outside else
                            (PASS if worst_v <= phi_vc_stress else FAIL),
                            worst_v, phi_vc_stress, "MPa", worst_combo,
                            f"ACI 318-19 Table 22.6.5.2 with "
                            f"λs={lambda_s_p:.3f} (22.5.5.1.3; 13.2.6.2 "
                            "permits neglecting it for two-way isolated "
                            "footings — applied conservatively); "
                            f"bo={bo:.0f} mm, d={d_avg:.0f} "
                            f"mm (mean of final-bar depths {d_x:.0f}/{d_z:.0f}), "
                            f"Vu={worst_vu_p:.1f} kN, αs=40 interior assumed"
                            + ("; critical section reaches footing edge — "
                               "interior assumption NOT VERIFIED."
                               if crit_outside else ".")))

        for dir_x in (True, False):
            d_mm = d_x if dir_x else d_z
            r = flex[dir_x]
            checks.append(Check("flexureX" if dir_x else "flexureZ",
                                f"Flexure {'X' if dir_x else 'Z'} (bottom)",
                                r["status"], r["muKnM"],
                                r.get("phiMnKnM"), "kN·m",
                                r["combination"],
                                f"Mu enveloped over ULS combinations at pedestal "
                                f"face, d={d_mm:.0f} mm from final "
                                f"Ø{r['barDiaMm']:.0f} bars on {p['coverMm']:.0f} "
                                f"mm cover. As,req="
                                f"{r['asRequiredMm2']:.0f} mm², provided "
                                f"{r['barCount']}Ø{r['barDiaMm']:.0f} "
                                f"({r['asProvidedMm2']:.0f} mm²) @ "
                                f"{r['spacingMm']:.0f} mm. {r['note']}"))
            checks.append(Check("anchorageX" if dir_x else "anchorageZ",
                                f"Development/anchorage {'X' if dir_x else 'Z'}",
                                PASS if r["developmentLengthMm"]
                                <= r["availableLengthMm"] else FAIL,
                                r["developmentLengthMm"], r["availableLengthMm"],
                                "mm", r["combination"],
                                f"ACI 318-19 §25.4.2 simplified ld (ψt=ψe=1, "
                                f"ψs={r['psiS']:g} for db={r['barDiaMm']:g} mm "
                                f"({'≤' if r['barDiaMm'] <= 19 else '>'} 19 mm), "
                                f"cb={r.get('cbMm', 0):.0f} mm = min(cover+db/2, "
                                "spacing/2) per §25.4.2.3, "
                                "Ktr=0, (cb+Ktr)/db capped 2.5, ld ≥ 300 mm); "
                                "available = cantilever − cover."))

        gov_pu = max(base.n for _c, base, _s in rc_rows)
        min_uls = min(base.n for _c, base, _s in uls_rows) if uls_rows else gov_pu
        max_ecc = max(max(abs(base.ex) / (b / 12), abs(base.ez) / (l / 12))
                      for _c, base, _s in rc_rows)
        top_needed = min_uls < gov_pu * 0.5 and max_ecc > 1
        checks.append(Check("topSteel", "Top reinforcement",
                            NOT_VERIFIED if top_needed else NA,
                            reason="Hogging/uplift-type demand indicated; top mat "
                                   "design not verified by this engine version."
                            if top_needed else
                            "No hogging demand indicated under governing "
                            "combinations; minimum bottom steel governs."))
        if backfill_weight(p, b, l, h) > EPS and p.get("includeBackfill") is not False:
            notes.append("ULS net pressure excludes uniform footing self-weight "
                         "(cancels once); factored backfill pressure on the "
                         "footing is not separately verified.")

    # Checks this engine does not perform. They stay NOT_VERIFIED —
    # and therefore block an Overall PASS — until the engineer attests
    # an external verification WITH a reference (owner review
    # 2026-12-12: computed PASS must not read as complete verification).
    for cid, title, prefix, why in (
            ("settlement", "Settlement", "settlement",
             "no soil profile/compressibility data or settlement limit "
             "supplied to this engine; a bearing-pressure PASS does not "
             "verify settlement"),
            ("groundwater", "Groundwater", "groundwater",
             "no groundwater/table depth supplied; buoyancy/uplift and "
             "effective-stress effects are not verified")):
        attested = p.get(prefix + "VerifiedByEngineer") is True
        ref = str(p.get(prefix + "VerificationRef") or "").strip()
        if attested and ref:
            checks.append(Check(
                cid, title, PASS,
                reason=f"Not computed by this engine; engineer attests "
                       f"external verification — reference: {ref}."))
        elif attested:
            checks.append(Check(
                cid, title, NOT_VERIFIED,
                reason=f"Not performed by this engine, and the engineer "
                       f"attestation ({prefix}VerifiedByEngineer) has no "
                       f"reference — set {prefix}VerificationRef citing "
                       f"the external check."))
        else:
            checks.append(Check(
                cid, title, NOT_VERIFIED,
                reason=f"Not performed: {why}. Supply the data, or set "
                       f"{prefix}VerifiedByEngineer=true with "
                       f"{prefix}VerificationRef citing the external check."))

    def _verdict(subset):
        return (FAIL if any(c.status == FAIL for c in subset)
                else NOT_VERIFIED
                if any(c.status == NOT_VERIFIED for c in subset)
                else PASS)

    computed_overall = _verdict(
        [c for c in checks if c.id not in ("settlement", "groundwater")])
    not_performed = [c.title for c in checks
                     if c.id in ("settlement", "groundwater")
                     and c.status == NOT_VERIFIED]
    overall = _verdict(checks)
    notes.append("Overall PASS requires every check, including "
                 "settlement and groundwater; a computed-checks PASS "
                 "alone is not a complete verification.")
    notes.append("barDiaXMm/barDiaZMm are the footing BOTTOM (mat) bar "
                 "diameters in X/Z (not pedestal bars); the engine provides "
                 "exactly those diameters or fails explicitly — it never "
                 "substitutes another diameter.")
    notes.append("Axes: X/Z in plan, Y down, Fy positive compression; "
                 "q=N/A+Mz·x/Iz−Mx·z/Ix; Mbase=M+r×F.")
    notes.append(f"Code basis: {p['codeBasis']}. SBC edition/compliance NOT "
                 "claimed — confirm with responsible engineer.")
    notes.append("Reference-file comparison (Excel/Robot) NOT VERIFIED unless "
                 "source files are supplied and aligned.")
    return Result(overall, b_mm, l_mm, h_mm, checks, reinf, trials or [],
                  combos, notes, preliminary=overall != PASS,
                  mode=p.get("mode", "MANUAL"),
                  input_size={"bMm": p["bMm"], "lMm": p["lMm"], "hMm": p["hMm"]},
                  combination_results=combination_results,
                  computed_overall=computed_overall,
                  not_performed=not_performed)


def _quick_bearing(p, b_mm, l_mm, h_mm, combos, missing):
    """SLS bearing screen for AUTO (mirrors JS quickBearing): exact
    same qmax/status as evaluate's bearing check, without the RC
    envelope — impossible AUTO searches must not hang (review r2)."""
    b, l, h = b_mm / 1000, l_mm / 1000, h_mm / 1000
    adj = (p["gammaSoilKnM3"] * p["foundingDepthMm"] / 1000.0
           if p["pressureBasis"] == "NET" else 0.0)
    worst, worst_combo, blocked, any_sls = -math.inf, "", None, False
    for c in combos:
        if c["level"] != "SLS" or combo_missing(c, missing or []):
            continue
        any_sls = True
        base = to_base(combine(p, c), p, b, l, h, c, True)
        pr = solve_pressure(base.n, base.mx, base.mz, b, l)
        if pr["qmax"] is not None and pr["supported"]:
            if pr["qmax"] - adj > worst:
                worst, worst_combo = pr["qmax"] - adj, c["id"]
        elif blocked is None:
            blocked = f"{c['id']}: {pr['reason']}"
    if blocked:
        return NOT_VERIFIED, (None if worst == -math.inf else worst), blocked
    if not any_sls:
        return NOT_VERIFIED, None, "No SLS combination evaluated."
    return (PASS if worst <= p["qaKpa"] else FAIL), worst, worst_combo


def auto_size(p, combos, missing=None, gaps_core=None) -> Result:
    trials: list[dict] = []
    step = float(p["autoStepMm"]) if safe_number(p.get("autoStepMm")) \
        and float(p["autoStepMm"]) > 0 else 100.0
    bearing_only = p.get("autoCriterion") == "BEARING_ONLY"
    # Bounded candidate generation (review r3 #5): count by index
    # arithmetic BEFORE looping — a step that cannot advance in
    # floating point (1e-300) or a huge range must terminate with
    # NOT_VERIFIED, never hang / exhaust memory.
    def _dims(lo, hi):
        if not (math.isfinite(lo) and math.isfinite(hi)) or hi < lo:
            return None
        span_steps = (hi - lo) / step
        if not math.isfinite(span_steps) or span_steps > 400:
            return None
        n = int(math.floor(span_steps + 1e-9)) + 1
        return [lo + i * step for i in range(n)]
    candidates = []
    if p.get("autoSquareOnly"):
        lo = (float(p["autoMinMm"]) if p.get("autoMinMm") is not None else
              math.ceil((max(p["pedestalBMm"], p["pedestalLMm"]) + 300) / step) * step)
        hi = float(p["autoMaxMm"]) if p.get("autoMaxMm") is not None else 4000.0
        dims = _dims(lo, hi)
        candidates = [(v, v) for v in dims] if dims is not None else None
    else:
        min_b = (float(p["autoMinMm"]) if p.get("autoMinMm") is not None else
                 math.ceil((p["pedestalBMm"] + 300) / 50.0) * 50)
        min_l = (float(p["autoMinMm"]) if p.get("autoMinMm") is not None else
                 math.ceil((p["pedestalLMm"] + 300) / 50.0) * 50)
        max_s = float(p["autoMaxMm"]) if p.get("autoMaxMm") is not None else 4000.0
        ratio = p["bMm"] / p["lMm"]
        dims_b, dims_l = _dims(min_b, max_s), _dims(min_l, max_s)
        if dims_b is None or dims_l is None or len(dims_b) * len(dims_l) > 20000:
            candidates = None
        else:
            candidates = [(bb, ll) for bb in dims_b for ll in dims_l
                          if ratio * 0.8 <= bb / ll <= ratio * 1.25]
            candidates.sort(key=lambda t: (t[0] * t[1], abs(t[0] - t[1])))
    if candidates is None:
        r = evaluate(p, p["bMm"], p["lMm"], p["hMm"], combos, None,
                     missing, gaps_core)
        r.checks.insert(0, Check(
            "autoSearch", "AUTO search bounds", NOT_VERIFIED,
            reason="AUTO candidate count is unbounded for the given "
                   "autoMinMm/autoMaxMm/autoStepMm (step too small for "
                   "the range, or range too large); search refused "
                   "instead of hanging. Increase autoStepMm or narrow "
                   "the range."))
        r.overall = FAIL if any(c.status == FAIL for c in r.checks) else NOT_VERIFIED
        r.computed_overall = r.overall
        r.preliminary = True
        return r
    h = float(p["hMm"])
    h_max = min(2000.0, h + 500.0)
    best: Result | None = None
    last_tried: Result | None = None
    while h <= h_max:
        accepted_found = False
        thickness_could_help = False
        for cb, cl in candidates:
            qb_status, qb_qmax, qb_why = _quick_bearing(
                p, float(cb), float(cl), h, combos, missing)
            if qb_status != PASS:
                if len(trials) < 200:
                    trials.append({
                        "bMm": cb, "lMm": cl, "hMm": h,
                        "qMaxKpa": qb_qmax,
                        "footingWeightKn": footing_weight(
                            p, cb / 1000, cl / 1000, h / 1000),
                        "backfillWeightKn": backfill_weight(
                            p, cb / 1000, cl / 1000, h / 1000),
                        "governing": "Soil bearing", "accepted": False,
                        "rejectionReason": f"bearing {qb_status}: {qb_why}"})
                continue
            r = evaluate(p, float(cb), float(cl), h, combos, None,
                         missing, gaps_core)
            last_tried = r
            bearing = next((c for c in r.checks if c.id == "bearing"), None)
            hard_fail = [c for c in r.checks if c.status == FAIL]
            accepted = (bearing is not None and bearing.status == PASS) \
                if bearing_only else \
                (not hard_fail and bearing is not None and bearing.status == PASS)
            if bearing_only:
                reject = (f"bearing {bearing.status if bearing else '?'}: qmax="
                          f"{bearing.demand:.3f}" if bearing and bearing.demand is not None
                          else "bearing ?: qmax=—") + \
                         f" kPa vs qa={p['qaKpa']} kPa" + \
                         (f" — {bearing.reason}" if bearing and bearing.reason else "")
            else:
                reject = ("; ".join(f"{c.title}: {c.reason}" for c in hard_fail)
                          or "bearing not verified/pass")
            if len(trials) < 200 or accepted:
                trials.append({
                    "bMm": cb, "lMm": cl, "hMm": h,
                    "qMaxKpa": bearing.demand if bearing else None,
                    "footingWeightKn": footing_weight(p, cb / 1000, cl / 1000, h / 1000),
                    "backfillWeightKn": backfill_weight(p, cb / 1000, cl / 1000, h / 1000),
                    "governing": hard_fail[0].title if hard_fail
                                 else (bearing.title if bearing else ""),
                    "accepted": accepted,
                    "rejectionReason": "" if accepted else reject})
            if hard_fail and all(c.id.startswith(
                    ("shear", "punching", "flexure", "anchorage"))
                    for c in hard_fail):
                thickness_could_help = True
            if accepted:
                best, accepted_found = r, True
                break
            if (not bearing_only and bearing is not None
                    and bearing.status == PASS and hard_fail and
                    all(c.id.startswith(("shear", "punching", "flexure"))
                        for c in hard_fail)):
                best = r
                break
        if accepted_found or bearing_only:
            break
        if best is not None and not any(c.status == FAIL for c in best.checks):
            break
        # Thicker only helps RC checks; coverage/torsion/ULS-envelope/
        # uplift/bearing failures were already scanned over every plan
        # size at this thickness — do not rescan them 30 times.
        if not thickness_could_help:
            break
        h += 50
        best = None
    if best is None and last_tried is None and candidates:
        cb, cl = max(candidates, key=lambda t: t[0] * t[1])
        last_tried = evaluate(p, float(cb), float(cl), float(p["hMm"]),
                              combos, None, missing, gaps_core)
    r = best or last_tried or evaluate(p, p["bMm"], p["lMm"], p["hMm"], combos,
                                       None, missing, gaps_core)
    r.trials = trials
    r.notes = r.notes + [
        "AUTO (BEARING_ONLY): square/step search as configured; accepted size "
        "passes bearing only — overall status still reflects every other "
        "check, NOT VERIFIED items are not a general pass. Rejected trials "
        "list qmax vs qa." if bearing_only else
        f"AUTO: bounded trials ({step:g} mm plan steps, 50 mm thickness "
        "steps); NOT VERIFIED items never counted as PASS and did not "
        "trigger enlargement."] + ([] if best else [
        "AUTO: no candidate in the configured range was accepted; "
        "largest/last tried size shown with its failing checks — not a pass."])
    return r


def design(raw: dict) -> tuple[Result, list[str]]:
    """Entry point: returns (result, input gaps)."""
    if not isinstance(raw, dict):
        raw = {"_invalid": raw}
    p, gaps = normalize(raw)
    if "_invalid" in raw:
        gaps = gaps + ["project JSON must be an object"]
    combos = p["combinations"] if isinstance(p.get("combinations"), list) and p["combinations"] else (default_combinations() if not p.get("combinations") else [])
    missing = missing_components(raw)
    gaps_core = [k for k in CORE_KEYS if k not in raw]
    errors = validate(p)
    if errors:
        dims = [safe_number(p[k]) or DEFAULTS[k]
                for k in ("bMm", "lMm", "hMm")]
        return Result(NOT_VERIFIED, dims[0], dims[1], dims[2],
                      [Check("input", "Input validation", NOT_VERIFIED,
                             reason="; ".join(errors)),
                       Check("settlement", "Settlement", NOT_VERIFIED,
                             reason="Not performed: invalid input."),
                       Check("groundwater", "Groundwater", NOT_VERIFIED,
                             reason="Not performed: invalid input.")],
                      [], [], combos,
                      ["Invalid input — no design performed."], True,
                      mode=p.get("mode", "MANUAL"),
                      input_size={"bMm": p["bMm"], "lMm": p["lMm"],
                                  "hMm": p["hMm"]},
                      computed_overall=NOT_VERIFIED,
                      not_performed=["Settlement", "Groundwater"]), gaps
    if p["mode"] == "AUTO":
        return auto_size(p, combos, missing, gaps_core), gaps
    return evaluate(p, p["bMm"], p["lMm"], p["hMm"], combos, None,
                    missing, gaps_core), gaps
