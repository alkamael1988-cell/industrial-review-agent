/* Generate standalone A4 HTML calculation reports for one RC case (RC-01)
   and one steel case (ST-02) from the validation case files.
   Run: node validation/make-reports.js
   PDF: libreoffice --headless --convert-to pdf validation/reports/*.html */
"use strict";
const fs = require("fs"), path = require("path");
const E = require(path.join(__dirname, "..", "engine.js"));
const esc = s => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
const fmt = (n, d = 2) => (n === null || n === undefined || !isFinite(n)) ? "—" : Number(n).toFixed(d);
function report(caseFile, titleAr) {
  const raw = JSON.parse(fs.readFileSync(path.join(__dirname, "cases", caseFile), "utf8"));
  const [r, gaps] = E.design(raw);
  const loads = Object.entries(raw.loads).map(([c, v]) =>
    `<tr><td><b>${c}</b></td>${["fx","fy","fz","mx","my","mz"].map(k =>
      `<td>${v[k] === null || v[k] === undefined ? "— missing" : fmt(v[k], 1)}</td>`).join("")}</tr>`).join("");
  const combos = (r.combinationResults || []).map(c => {
    const p = c.pressure || {};
    return `<tr><td><b>${esc(c.id)}</b> (${c.level})</td><td>${fmt(c.n,1)}</td><td>${fmt(c.mx,1)}</td>` +
      `<td>${fmt(c.mz,1)}</td><td>${fmt(p.qmax)}</td><td>${fmt(p.qmin)}</td>` +
      `<td>${fmt(p.contactPct,1)}</td><td>${esc(p.qmaxAt || p.status || "—")}</td></tr>`;
  }).join("");
  const checks = r.checks.map(c =>
    `<tr><td><b>${esc(c.title)}</b><br><small>${esc(c.reason)}</small></td>` +
    `<td class="${c.status}">${c.status.replace("_"," ")}</td>` +
    `<td>${fmt(c.demand)} ${esc(c.unit)}</td><td>${fmt(c.capacity)}</td>` +
    `<td>${esc(c.combination || "—")}</td></tr>`).join("");
  const reinf = (r.reinforcement || []).map(x =>
    `<tr><td>${x.direction}</td><td>${fmt(x.asRequiredMm2,0)}</td><td>${fmt(x.asProvidedMm2,0)}</td>` +
    `<td>${x.barCount} Ø${fmt(x.barDiaMm,0)}</td><td>${fmt(x.spacingMm,0)}</td>` +
    `<td>${fmt(x.developmentLengthMm,0)} / ${fmt(x.availableLengthMm,0)}</td><td class="${x.status}">${x.status}</td></tr>`).join("");
  return `<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<title>Footing Design Pro — ${esc(raw.name)}</title>
<style>body{font-family:'Segoe UI',Tahoma,Arial,sans-serif;color:#15222E;margin:24px;font-size:13px}
h1{font-size:20px;color:#0E2A47;margin:0}h2{font-size:15px;color:#0E2A47;border-bottom:2.5px solid #EA580C;padding-bottom:4px;margin:18px 0 8px}
table{border-collapse:collapse;width:100%;font-size:12.5px}th{background:#EAF0F6;color:#0E2A47;border:1px solid #C4D2DF;padding:6px}
td{border:1px solid #C4D2DF;padding:6px;vertical-align:top}.PASS{color:#177245;font-weight:700}
.FAIL{color:#C22F2F;font-weight:700}.NOT_VERIFIED{color:#A86A04;font-weight:700}.NA{color:#5C6A75}
.kv{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:6px 18px}
.disc{background:#FFF6E0;border:1px solid #E8A33D;border-radius:6px;padding:10px 13px;margin-top:16px;line-height:1.7}
@page{size:A4;margin:12mm}@media print{body{margin:0}}</style></head><body>
<h1>Footing Design Pro — مذكرة حساب قاعدة (${esc(titleAr)})</h1>
<p>${esc(raw.name)} · الحكم الكلي: <b class="${r.overall}">${r.overall}</b>${r.notPerformed && r.notPerformed.length ? ` (${r.notPerformed.length} فحص غير منفذ: الهبوط والمياه الجوفية)` : ""} · الفحوص المحسوبة: <b class="${r.computedOverall}">${r.computedOverall}</b> · الوضع: ${esc(r.mode)}</p>
<div class="kv">
<div>مقاس الإدخال: <b dir="ltr">${fmt(raw.bMm,0)}×${fmt(raw.lMm,0)}×${fmt(raw.hMm,0)} mm</b></div>
<div>المقاس المعتمد: <b dir="ltr">${fmt(r.bMm,0)}×${fmt(r.lMm,0)}×${fmt(r.hMm,0)} mm</b></div>
<div>الرقبة/القاعدة المعدنية: <b dir="ltr">${fmt(raw.pedestalBMm,0)}×${fmt(raw.pedestalLMm,0)} mm</b></div>
<div>qa: <b dir="ltr">${fmt(raw.qaKpa,0)} kPa (${esc(raw.pressureBasis)})</b></div>
<div>f′c / fy: <b dir="ltr">${fmt(raw.fcMpa,0)} / ${fmt(raw.fyMpa,0)} MPa</b></div>
<div>الأوزان: مركزية <b dir="ltr">${fmt(raw.centralWeightKn || 0,0)} kN</b>، ذاتية ${raw.includeSelfWeight === false ? "off" : "on"}، ردم ${raw.includeBackfill === false ? "off" : "on"}</div>
<div>نقطة الحمل r: <b dir="ltr">${raw.loadPointMm ? [raw.loadPointMm.x, raw.loadPointMm.y, raw.loadPointMm.z].join(", ") + " mm" : "top of footing"}</b></div>
</div>
<p>المحاور: X/Z في المسقط، Y لأسفل، Fy موجبة ضغط، q=N/A+Mz·x/Iz−Mx·z/Ix، Mbase=M+r×F. التلامس الجزئي يُحل بضغط انضغاطي فقط مع اتزان القوة والعزوم.</p>
<h2>الأحمال (kN, kN·m)</h2>
<table><tr><th>Case</th><th>Fx</th><th>Fy</th><th>Fz</th><th>Mx</th><th>My</th><th>Mz</th></tr>${loads}</table>
<h2>نتائج التركيبات عند قاع الأساس</h2>
<table><tr><th>Combination</th><th>N kN</th><th>Mx</th><th>Mz</th><th>qmax kPa</th><th>qmin kPa</th><th>Contact %</th><th>qmax at</th></tr>${combos}</table>
<h2>الفحوصات</h2>
<table><tr><th>Check</th><th>Status</th><th>Demand</th><th>Capacity</th><th>Governing</th></tr>${checks}</table>
${reinf ? `<h2>التسليح السفلي</h2><table><tr><th>Dir</th><th>As req</th><th>As prov</th><th>Bars</th><th>Spacing</th><th>ld / avail mm</th><th>Status</th></tr>${reinf}</table>` : ""}
${gaps.length ? `<h2>فجوات المدخلات</h2><ul>${gaps.map(g => `<li>${esc(g)}</li>`).join("")}</ul>` : ""}
<h2>ملاحظات</h2><ul>${r.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul>
<div class="disc">تنبيه: مذكرة حساب أولية للمراجعة الهندسية فقط — NOT FOR CONSTRUCTION. مطابقة SBC غير مؤكدة؛ يجب تأكيد إصدار الكود الحاكم واعتماد المهندس المسؤول قبل أي استخدام إنشائي.</div>
</body></html>`;
}
const outDir = path.join(__dirname, "reports");
fs.mkdirSync(outDir, { recursive: true });
fs.writeFileSync(path.join(outDir, "RC-01-report.html"), report("RC-01.json", "نموذج خرساني RC-01"));
fs.writeFileSync(path.join(outDir, "ST-02-report.html"), report("ST-02.json", "نموذج استيل ST-02"));
console.log("wrote", outDir);
