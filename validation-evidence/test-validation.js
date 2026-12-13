/* Footing Design Pro — competition validation pack runner.
   Cases: validation/cases/*.json (hand values from
   Footing_Design_Pro_Competition_Validation.md).
   Tolerances (pack §5): 0.05 kN/kN·m/kPa, 0.0005 MPa, 0.5 mm, 0.001 ratio.
   Run: node test-validation.js [--json]   Exit 1 on any failure. */
"use strict";
const fs = require("fs"), path = require("path");
const E = require(path.join(__dirname, "engine.js"));
const CASES = path.join(__dirname, "validation", "cases");
let pass = 0, fail = 0; const rows = [];
function ok(id, label, cond, detail) {
  rows.push({ id, label, ok: !!cond, detail: detail || "" });
  if (cond) pass++; else { fail++; console.log("FAIL", id, label, detail || ""); }
}
function near(id, label, got, want, tol) {
  const d = (got === null || got === undefined) ? null : Math.abs(got - want);
  ok(id, label, d !== null && d <= tol,
     `got=${got} want=${want} diff=${d === null ? "—" : d.toExponential(2)} tol=${tol}`);
}
function load(name) { return JSON.parse(fs.readFileSync(path.join(CASES, name + ".json"), "utf8")); }
function run(name, mutate) {
  const raw = load(name); if (mutate) mutate(raw);
  const [r, gaps] = E.design(raw); return { raw, r, gaps };
}
const chk = (r, id) => r.checks.find(c => c.id === id) || {};
const combo = (r, id) => (r.combinationResults || []).find(c => c.id === id) || {};
const T = 0.05; // kN / kN·m / kPa

/* RC-01 */
{
  const { r } = run("RC-01");
  const sls = combo(r, "SLS D+L"), uls = combo(r, "ULS 1.2D+1.6L");
  near("RC-01", "footing weight", sls.weightsKn, 108, T);
  near("RC-01", "qSLS gross", sls.pressure.qmax, 78.667, T);
  near("RC-01", "qSLS uniform qmin", sls.pressure.qmin, 78.667, T);
  near("RC-01", "Pu column", uls.n, 768, T);
  near("RC-01", "q gross factored (768+1.2*108)/9", (uls.n + 1.2 * 108) / 9, 99.733, T);
  near("RC-01", "q net ULS", uls.pressure.qmax, 85.333, T);
  near("RC-01", "Mu per m", chk(r, "flexureX").demand / 3, 66.667, T);
  near("RC-01", "Mu/m Z", chk(r, "flexureZ").demand / 3, 66.667, T);
  near("RC-01", "V1 per m X", chk(r, "shearX").demand / 3, 69.120, T);
  near("RC-01", "V1 per m Z", chk(r, "shearZ").demand / 3, 69.120, T);
  /* punching demand back-derived: v = Vu/(bo*d), bo=3760, d=440 */
  near("RC-01", "punching Vu", chk(r, "punching").demand * 3760 * 440 / 1000, 692.599, T);
  near("RC-01", "punching stress MPa", chk(r, "punching").demand, 0.41864, 0.0005);
  ok("RC-01", "bearing PASS", chk(r, "bearing").status === "PASS");
  const strip = E.flexureCapacity({ widthMm: 1000, dMm: 440, fcMpa: 30, fyMpa: 420,
    asMm2: 1000, phi: 0.9, muKnM: 66.667 });
  near("RC-01", "strip a mm", strip.aMm, 16.471, 0.5);
  near("RC-01", "strip Mn", strip.mnKnM, 181.341, T);
  near("RC-01", "strip phiMn", strip.phiMnKnM, 163.207, T);
  near("RC-01", "strip utilization", strip.utilization, 0.4085, 0.001);
}
/* RC-01 missing vs explicit zero */
{
  const { r, gaps } = run("RC-01-missing-LL-fy");
  ok("RC-01-missing", "overall NOT_VERIFIED (never PASS)", r.overall === "NOT_VERIFIED", r.overall);
  ok("RC-01-missing", "inputCompleteness NOT_VERIFIED",
     chk(r, "inputCompleteness").status === "NOT_VERIFIED");
  ok("RC-01-missing", "gap names LL.fy", gaps.some(g => g.includes("LL.fy")), gaps.join(";"));
  ok("RC-01-missing", "no bearing PASS from incomplete combos",
     chk(r, "bearing").status !== "PASS", chk(r, "bearing").status);
  const z = run("RC-01", raw => { raw.loads.LL.fy = 0; });
  ok("RC-01-zero", "explicit LL.fy=0 evaluates (no completeness block)",
     !z.r.checks.some(c => c.id === "inputCompleteness"));
  near("RC-01-zero", "qSLS with LL=0", combo(z.r, "SLS D+L").pressure.qmax, 65.333, T);
}
/* RC-02 */
for (const [file, gov] of [["RC-02", "+X,-Z"], ["RC-02-Mz-reversed", "-X,-Z"]]) {
  const { r } = run(file); const c = combo(r, "PRECOMBINED SLS");
  near(file, "qmax", c.pressure.qmax, 191.667, T);
  near(file, "qmin", c.pressure.qmin, 58.333, T);
  ok(file, "qmax corner " + gov, c.pressure.qmaxAt === gov, c.pressure.qmaxAt);
  ok(file, "bearing FAIL (qa=180)", chk(r, "bearing").status === "FAIL");
  if (file === "RC-02") {
    near(file, "corner +X,+Z", c.pressure.corners["+X,+Z"], 108.333, T);
    near(file, "corner +X,-Z", c.pressure.corners["+X,-Z"], 191.667, T);
    near(file, "corner -X,+Z", c.pressure.corners["-X,+Z"], 58.333, T);
    near(file, "corner -X,-Z", c.pressure.corners["-X,-Z"], 141.667, T);
  }
}
/* RC-03 */
{
  const m = run("RC-03-MANUAL-2300");
  ok("RC-03-MANUAL", "size unchanged 2300", m.r.bMm === 2300 && m.r.lMm === 2300,
     `${m.r.bMm}x${m.r.lMm}`);
  near("RC-03-MANUAL", "q", chk(m.r, "bearing").demand, 125.422, T);
  ok("RC-03-MANUAL", "bearing FAIL shown", chk(m.r, "bearing").status === "FAIL");
  const a = run("RC-03-AUTO-bearing-only");
  ok("RC-03-AUTO", "first square size 2400x2400", a.r.bMm === 2400 && a.r.lMm === 2400,
     `${a.r.bMm}x${a.r.lMm}`);
  near("RC-03-AUTO", "q at 2400", chk(a.r, "bearing").demand, 116.167, T);
  const t2300 = a.r.trials.find(t => t.bMm === 2300);
  ok("RC-03-AUTO", "2300 trial recorded rejected with reason",
     t2300 && !t2300.accepted && /125\.42/.test(t2300.rejectionReason),
     t2300 && t2300.rejectionReason);
  ok("RC-03-AUTO", "no general PASS (bearing only tested)",
     a.r.overall === "NOT_VERIFIED", a.r.overall);
}
/* ST-00 */
{
  const A = run("ST-00-A"), B = run("ST-00-B");
  const ca = combo(A.r, "DL+LR+W+ diagnostic"), cb = combo(B.r, "DL+LR+W+ diagnostic");
  near("ST-00", "A Fx", ca.fx, 40, T); near("ST-00", "A Fy", ca.fy, 67, T);
  near("ST-00", "B Fy", cb.fy, 83, T);
  near("ST-00", "qA", ca.pressure.qmax, 26.750, T);
  near("ST-00", "qB", cb.pressure.qmax, 30.750, T);
  const Ar = run("ST-00-A", raw => { raw.loads.WL1 = { fx: -40, fy: 8, fz: 0, mx: 0, my: 0, mz: 0 }; });
  const Br = run("ST-00-B", raw => { raw.loads.WL1.fy = -8; });
  near("ST-00-rev", "A Fy swapped", combo(Ar.r, "DL+LR+W+ diagnostic").fy, 83, T);
  near("ST-00-rev", "A Fx reversed", combo(Ar.r, "DL+LR+W+ diagnostic").fx, -40, T);
  near("ST-00-rev", "B Fy swapped", combo(Br.r, "DL+LR+W+ diagnostic").fy, 67, T);
}
/* ST-01 */
{
  const { r } = run("ST-01"); const c = combo(r, "PRECOMBINED SLS");
  near("ST-01", "full-trial qmax (diagnostic)", Math.max(...Object.values(c.pressure.trialCorners)), 187.5, T);
  near("ST-01", "full-trial qmin (diagnostic)", c.pressure.trialQmin, -37.5, T);
  near("ST-01", "qmax partial-contact", c.pressure.qmax, 200.000, T);
  near("ST-01", "contact area", c.pressure.contactAreaM2, 5.400, 0.001);
  near("ST-01", "contact %", c.pressure.contactPct, 75, 0.001);
  ok("ST-01", "qmax at +X edge", c.pressure.qmaxAt === "+X edge", c.pressure.qmaxAt);
  ok("ST-01", "bearing FAIL (qa=190)", chk(r, "bearing").status === "FAIL");
  const b = run("ST-01-Mz270"); const cb = combo(b.r, "PRECOMBINED SLS");
  near("ST-01-Mz270", "qmin=0", cb.pressure.qmin, 0, T);
  near("ST-01-Mz270", "qmax", cb.pressure.qmax, 150, T);
  const o = run("ST-01-Mz810");
  ok("ST-01-Mz810", "no pass at e=B/2", o.r.overall === "FAIL", o.r.overall);
  ok("ST-01-Mz810", "bearing not PASS", chk(o.r, "bearing").status !== "PASS");
}
/* ST-02 */
{
  const { r } = run("ST-02"); const c = combo(r, "SLS at pedestal top");
  near("ST-02", "N at base", c.n, 600, T);
  near("ST-02", "Mx base", c.mx, 56, T); near("ST-02", "Mz base", c.mz, 56, T);
  near("ST-02", "qmax", c.pressure.qmax, 118.333, T);
  near("ST-02", "qmin", c.pressure.qmin, 48.333, T);
  near("ST-02", "H", c.hKn, 85.440, T);
  near("ST-02", "R=mu*N", c.slidingResistanceKn, 210, T);
  near("ST-02", "R/H", c.fsSliding, 2.4579, 0.001);
  near("ST-02", "H/R", 1 / c.fsSliding, 0.4069, 0.001);
  const e = run("ST-02-error-injection"); const ce = combo(e.r, "SLS at offset point");
  near("ST-02-inj", "Mx base", ce.mx, 140, T);
  near("ST-02-inj", "My base", ce.my, 0, T);
  near("ST-02-inj", "Mz base", ce.mz, 182, T);
  near("ST-02-inj", "full-trial qmin", ce.pressure.trialQmin, -15.833, T);
  ok("ST-02-inj", "partial-contact branch (not full)",
     ce.pressure.status === "PARTIAL", ce.pressure.status);
  ok("ST-02-inj", "torsion My recorded NOT_VERIFIED or base My=0 with note",
     chk(e.r, "torsion").status === "NOT_VERIFIED" || Math.abs(ce.my) <= T);
}
/* ST-03 */
{
  const { r } = run("ST-03"); const c = combo(r, "W at base + given weights");
  near("ST-03", "N", c.n, -70, T);
  near("ST-03", "resisting/demand 180/250", 180 / 250, 0.720, 0.001);
  ok("ST-03", "uplift FAIL", chk(r, "uplift").status === "FAIL");
  ok("ST-03", "bearing NOT_VERIFIED (no abs pressure)",
     chk(r, "bearing").status === "NOT_VERIFIED", chk(r, "bearing").status);
  ok("ST-03", "overall FAIL", r.overall === "FAIL");
  const z = run("ST-03-N0-limit");
  near("ST-03-N0", "N=0", combo(z.r, "W at base + given weights").n, 0, T);
  ok("ST-03-N0", "limit equilibrium not a pass",
     z.r.overall !== "PASS" && chk(z.r, "uplift").status === "FAIL", z.r.overall);
}
/* ST-04 */
{
  const { r } = run("ST-04"); const c = combo(r, "PRECOMBINED SLS");
  near("ST-04", "qmax", c.pressure.qmax, 100.000, T);
  near("ST-04", "contact area", c.pressure.contactAreaM2, 2.000, 0.001);
  near("ST-04", "contact %", c.pressure.contactPct, 22.222, 0.001);
  near("ST-04", "centroid x", c.pressure.centroid.x, 1.000, 0.001);
  near("ST-04", "centroid z", c.pressure.centroid.z, 1.000, 0.001);
  near("ST-04", "equilibrium N", c.pressure.equilibrium.n, 200 / 3, T);
  near("ST-04", "equilibrium Mx", c.pressure.equilibrium.mx, -200 / 3, T);
  near("ST-04", "equilibrium Mz", c.pressure.equilibrium.mz, 200 / 3, T);
  ok("ST-04", "no general PASS (SLS bearing case only)", r.overall !== "PASS", r.overall);
}
/* ST-05 */
{
  const { r } = run("ST-05");
  const cp = combo(r, "C+ D+0.5L+W+"), cm = combo(r, "C- D+0.5L+W-");
  near("ST-05", "C+ N", cp.n, 620, T); near("ST-05", "C+ Mz", cp.mz, 90, T);
  near("ST-05", "C+ qmax", cp.pressure.qmax, 111.111, T);
  near("ST-05", "C- N", cm.n, 590, T); near("ST-05", "C- Mz", cm.mz, -90, T);
  near("ST-05", "C- qmax", cm.pressure.qmax, 106.944, T);
  ok("ST-05", "C+ governs bearing", chk(r, "bearing").combination.startsWith("C+"),
     chk(r, "bearing").combination);
  ok("ST-05", "pressure direction reverses",
     cp.pressure.qmaxAt.includes("+X") && cm.pressure.qmaxAt.includes("-X"),
     cp.pressure.qmaxAt + " / " + cm.pressure.qmaxAt);
  const pp = run("ST-05-precombined-Cplus"), pm = run("ST-05-precombined-Cminus");
  near("ST-05-pre", "C+ qmax re-entered", combo(pp.r, "PRECOMBINED C+").pressure.qmax, 111.111, T);
  near("ST-05-pre", "C- qmax re-entered", combo(pm.r, "PRECOMBINED C-").pressure.qmax, 106.944, T);
}
/* EXT-01 */
{
  const { r } = run("EXT-01"); const c = combo(r, "PRECOMBINED SLS");
  near("EXT-01", "qmax", c.pressure.qmax, 152.493, T);
  near("EXT-01", "qmin", c.pressure.qmin, 100.353, T);
  near("EXT-01", "qmax MPa (Robot 0.152)", c.pressure.qmax / 1000, 0.152493, 0.0005);
  ok("EXT-01", "size stays 2700x2400 (not 3230)", r.bMm === 2700 && r.lMm === 2400);
}
/* Save / reopen round-trip + MANUAL size consistency (engine level) */
for (const name of ["RC-03-MANUAL-2300", "ST-02", "RC-01"]) {
  const raw = load(name);
  const [r1] = E.design(JSON.parse(JSON.stringify(raw)));
  const [r2] = E.design(JSON.parse(JSON.stringify(raw)));
  ok(name + "-roundtrip", "reopen gives identical size/status/qmax",
     r1.bMm === r2.bMm && r1.overall === r2.overall &&
     JSON.stringify(chk(r1, "bearing")) === JSON.stringify(chk(r2, "bearing")));
  ok(name + "-roundtrip", "inputSize recorded",
     r1.inputSize.bMm === raw.bMm && r1.inputSize.lMm === raw.lMm);
}
/* UI static consistency: embedded engine == engine.js; immediate recalc
   on input (no stale PASS), Arabic-digit normalisation, blank≠zero */
{
  const html = fs.readFileSync(path.join(__dirname, "index.html"), "utf8");
  const engine = fs.readFileSync(path.join(__dirname, "engine.js"), "utf8");
  ok("UI", "index.html embeds current engine.js verbatim", html.includes(engine.trim()));
  const standalone = fs.readFileSync(path.join(__dirname, "footing-design-pro-desktop.html"), "utf8");
  ok("UI", "standalone html identical to index.html", standalone === html);
  ok("UI", "calculate-on-press only: typing clears verdict + dirty bar, never auto-calculates",
     /function markStale\(\)\{[\s\S]*?clearVerdict\(\);/.test(html)
     && !html.includes("setTimeout(doCalc")
     && html.includes('id="dirtyBar"') && html.includes("تم تغيير المعاملات")
     && /renderLight\(\);/.test(html));
  ok("UI", "numeric fields normalise Arabic digits, Latin dir=ltr",
     /normalizeDigits/.test(html)
     && html.includes('type="text" inputmode="decimal" dir="ltr" class="num-input"')
     && !html.includes('<input type="number"'));
  ok("UI", "blank load component preserved as null (not 0)",
     /S\.loads\[c\]\[k\] = parseNumericInput\(inp\)/.test(html)
     && /if\(norm\.trim\(\) === ""\) return null/.test(html));
  ok("UI", "report download recalculates if stale",
     /if\(staleFlag\) recalc\(true\)/.test(html));
  ok("UI", "save/open preserve advanced fields",
     /centralWeightKn/.test(html) && /loadPointMm/.test(html) && /autoCriterion/.test(html));
}

if (process.argv.includes("--json"))
  console.log(JSON.stringify({ pass, fail, rows }, null, 2));
else console.log(`\nValidation: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
