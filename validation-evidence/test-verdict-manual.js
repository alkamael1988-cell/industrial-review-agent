/* Omar 2026-12-12 (competition UI): (1) PASS covers computed checks
   only — Overall is NOT_VERIFIED until settlement AND groundwater are
   attested by the engineer WITH references; (2) MANUAL dimensions are
   fixed on Calculate — a separate suggestion only, never applied.
   AUTO alone searches/corrects sizes. Run: node test-verdict-manual.js */
const E = require("./engine.js");
const fs = require("fs");
let n = 0, f = 0;
const ok = (name, cond, extra) => { n++; if (!cond) { f++; console.log("FAIL", name, extra || ""); } else console.log("ok", name, extra || ""); };
const z = () => ({ fx: 0, fy: 0, fz: 0, mx: 0, my: 0, mz: 0 });
function raw(mode, b, l, extra) {
  const loads = {}; for (const c of E.LOAD_CASES) loads[c] = z();
  Object.assign(loads.DL, { fy: 785 }); Object.assign(loads.LL, { fy: 250 });
  return Object.assign({ schemaVersion: 1, mode, clConfirmedDeadType: true,
    bMm: b, lMm: l, hMm: 600, pedestalBMm: 650, pedestalLMm: 650,
    pedestalOffsetXMm: 0, pedestalOffsetZMm: 0, coverMm: 75,
    barDiaXMm: 16, barDiaZMm: 16, qaKpa: 170, pressureBasis: "GROSS",
    foundingDepthMm: 1500, gammaSoilKnM3: 18, gammaConcreteKnM3: 25,
    frictionMu: 0.45, requiredFsSliding: 1.5, requiredFsOverturning: 1.5,
    allowPartialContact: false, fcMpa: 30, fyMpa: 410, lambdaConcrete: 1,
    includeSelfWeight: true, includeBackfill: true, centralWeightKn: 0,
    loadPointMm: null, effectiveDepthMm: null, autoSquareOnly: false,
    autoMinMm: null, autoMaxMm: 4000, autoStepMm: 100,
    autoCriterion: "ALL_CHECKS", loads, combinations: [] }, extra || {});
}
const chk = (r, id) => r.checks.find(c => c.id === id);

/* 1a. Computed PASS, no attestation -> Overall NOT_VERIFIED */
{
  const [r] = E.design(raw("MANUAL", 2750, 2750));
  console.log("MANUAL 2750:", r.overall, "/ computed", r.computedOverall,
              r.bMm + "x" + r.lMm + "x" + r.hMm);
  ok("computed checks PASS", r.computedOverall === "PASS");
  ok("Overall NOT_VERIFIED (settlement/groundwater not performed)",
     r.overall === "NOT_VERIFIED"
     && r.notPerformed.join(",") === "Settlement,Groundwater");
  ok("settlement + groundwater checks explicit NOT_VERIFIED",
     chk(r, "settlement").status === "NOT_VERIFIED"
     && chk(r, "groundwater").status === "NOT_VERIFIED"
     && /Not performed/.test(chk(r, "settlement").reason));
  ok("MANUAL dims exactly as entered", r.bMm === 2750 && r.lMm === 2750 && r.hMm === 600);
}
/* 1b. Attestation WITH references closes both -> Overall PASS */
{
  const [r] = E.design(raw("MANUAL", 2750, 2750, {
    settlementVerifiedByEngineer: true, settlementVerificationRef: "GEO-2026-114 §5",
    groundwaterVerifiedByEngineer: true, groundwaterVerificationRef: "GEO-2026-114 §3" }));
  ok("attested with refs -> Overall PASS",
     r.overall === "PASS" && r.notPerformed.length === 0
     && chk(r, "settlement").status === "PASS"
     && chk(r, "groundwater").status === "PASS", r.overall);
}
/* 1c. Attestation without reference does NOT close the check */
{
  const [r] = E.design(raw("MANUAL", 2750, 2750, {
    settlementVerifiedByEngineer: true, settlementVerificationRef: "  ",
    groundwaterVerifiedByEngineer: true, groundwaterVerificationRef: "GEO-1" }));
  ok("attestation without ref stays NOT_VERIFIED",
     r.overall === "NOT_VERIFIED" && r.notPerformed.join(",") === "Settlement"
     && chk(r, "groundwater").status === "PASS", r.overall);
}
/* 2a. MANUAL failing size: result as entered + separate suggestion */
{
  const input = raw("MANUAL", 2000, 2000);
  const [r] = E.design(input);
  const c = E.correctDimensions(input);
  console.log("MANUAL 2000:", r.overall, "/ computed", r.computedOverall,
              "suggestion", JSON.stringify(c.suggestion));
  ok("MANUAL failing result shown as entered (2000x2000x600)",
     r.bMm === 2000 && r.lMm === 2000 && r.hMm === 600
     && c.result.bMm === 2000 && c.result.lMm === 2000);
  ok("suggestion separate, never applied",
     c.applied === false && c.to === null && !!c.suggestion
     && c.suggestion.computedOverall === "PASS"
     && c.suggestedResult.computedOverall === "PASS");
  ok("suggestion only enlarges",
     c.suggestion.bMm >= 2000 && c.suggestion.lMm >= 2000 && c.suggestion.hMm >= 600);
  ok("input object untouched by suggestion search",
     input.bMm === 2000 && input.lMm === 2000 && input.hMm === 600);
}
/* 2b. MANUAL computed PASS: no suggestion needed */
{
  const c = E.correctDimensions(raw("MANUAL", 2750, 2750));
  ok("computed PASS -> no suggestion, dims fixed",
     c.applied === false && c.suggestion === null && c.alreadyComputedPass === true
     && c.result.bMm === 2750 && c.result.overall === "NOT_VERIFIED");
}
/* 2c. AUTO still searches/corrects, Overall stays NOT_VERIFIED */
{
  const [r] = E.design(raw("AUTO", 2000, 2000));
  console.log("AUTO from 2000:", r.overall, "/ computed", r.computedOverall,
              r.bMm + "x" + r.lMm + "x" + r.hMm);
  ok("AUTO enlarges to computed PASS",
     r.computedOverall === "PASS" && r.bMm * r.lMm > 2000 * 2000);
  ok("AUTO Overall NOT_VERIFIED until settlement/groundwater attested",
     r.overall === "NOT_VERIFIED" && r.notPerformed.length === 2);
}
/* UI wiring in all three HTML files */
for (const file of ["footing-design-pro-desktop.html",
                    "footing-design-pro-mobile.html", "index.html"]) {
  const html = fs.readFileSync(__dirname + "/" + file, "utf8");
  const engine = fs.readFileSync(__dirname + "/engine.js", "utf8").trim();
  ok(file + ": embeds current engine.js verbatim, exactly once",
     html.includes(engine) && html.split("Footing Design Pro — Desktop engine").length === 2);
  ok(file + ": Calculate never rewrites MANUAL dims",
     !html.includes("S.bMm = corr") && !html.includes("result = corr.result")
     && html.includes("MANUAL dimensions are FIXED")
     && html.includes("result.suggestion"));
  ok(file + ": verdict line separates Overall / computed / not performed",
     html.includes("function verdictLine") && html.includes("notPerformed")
     && html.includes("الحكم الكلي") && html.includes("الهبوط والمياه الجوفية"));
  ok(file + ": settlement/groundwater attestation fields wired",
     html.includes('id="f_settlementVerified"') && html.includes('id="f_settlementRef"')
     && html.includes('id="f_groundwaterVerified"') && html.includes('id="f_groundwaterRef"')
     && html.includes("settlementVerifiedByEngineer"));
  ok(file + ": no stale full-PASS correction wording",
     !html.includes("to a full PASS") && !html.includes("PASS كامل"));
}
console.log(n - f + "/" + n + " passed");
process.exit(f ? 1 : 0);
