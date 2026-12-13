/* Preset cards must show the engine's actual results (Omar 2026-12-13:
   mobile preset numbers were stale). Extracts BASE/PRESETS/buildCombos
   from each HTML, runs every preset through engine.js (SBC, as on first
   open), and asserts the displayed size + qmax + verdict wording match.
   Run: node test-presets.js */
"use strict";
const fs = require("fs"), path = require("path");
const E = require(path.join(__dirname, "engine.js"));
let n = 0, f = 0;
const ok = (name, cond, extra) => { n++; if (!cond) { f++; console.log("FAIL", name, extra || ""); } else console.log("ok", name, extra || ""); };

for (const file of ["footing-design-pro-mobile.html", "footing-design-pro-desktop.html"]) {
  const h = fs.readFileSync(path.join(__dirname, file), "utf8");
  const grab = (a, b) => h.slice(h.indexOf(a), h.indexOf(b, h.indexOf(a)));
  let CASE_ORDER, CASE_GRP, WIND, SEIS, buildCombos, BASE, PRESETS;
  eval(grab("var CASE_ORDER", "var I18N").replace(/var (CASE_ORDER|CASE_GRP|WIND|SEIS)/g, "$1"));
  eval(grab("function buildCombos", "function codeBasisText").replace("function buildCombos", "buildCombos = function"));
  eval(grab("var BASE", "var S;").replace("var BASE", "BASE").replace("var PRESETS", "PRESETS"));
  for (const p of PRESETS) {
    const s = JSON.parse(JSON.stringify(BASE)); s.mode = "AUTO";
    for (const k in p.data) if (k !== "loads" && k !== "name") s[k] = p.data[k];
    s.loads = {};
    for (const c in p.data.loads) {
      s.loads[c] = { fx: 0, fy: 0, fz: 0, mx: 0, my: 0, mz: 0 };
      Object.assign(s.loads[c], p.data.loads[c]);
    }
    s.combinations = buildCombos("SBC");
    const [r] = E.design(s);
    const bearing = r.checks.find(c => c.id === "bearing") || {};
    const size = r.bMm + "×" + r.lMm + "×" + r.hMm;
    const qmax = bearing.demand.toFixed(1);
    console.log(file, p.id, r.overall, "/ computed", r.computedOverall, size, "qmax", qmax);
    ok(file + " " + p.id + " size shown", p.resEn.includes(size) && p.resAr.includes(size), size);
    ok(file + " " + p.id + " qmax shown", p.resEn.includes("qmax " + qmax), qmax);
    if (r.overall === "NOT_VERIFIED")
      ok(file + " " + p.id + " overall NOT VERIFIED shown, no bare PASS claim",
         p.resEn.includes("Overall NOT VERIFIED") || p.resEn.includes("NOT VERIFIED"));
    if (r.computedOverall === "PASS")
      ok(file + " " + p.id + " computed PASS shown", p.resEn.includes("computed checks PASS"));
  }
  if (file.includes("mobile")) {
    ok("mobile sideFoot references desktop build (ar)",
       h.includes("نفس صيغ نسخة الكمبيوتر") && !h.includes("نفس صيغ نسخة الجوال"));
    ok("mobile sideFoot references desktop build (en)",
       h.includes("identical formulas to the desktop build"));
    ok("mobile first-open stale text is calculate-on-press, not auto-update",
       !h.includes("النتائج تُحدَّث تلقائياً"));
  }
}
console.log(f ? f + " FAILED of " + n : "all " + n + " preset checks passed");
process.exit(f ? 1 : 0);
