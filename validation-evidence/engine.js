/* Footing Design Pro — Desktop engine.
   Axes (validation pack): X and Z in plan, Y positive DOWNWARD, Fy positive
   in compression. B along X, L along Z.
     q(x,z) = N/A + Mz*x/Iz - Mx*z/Ix   (full-contact trial plane)
     Mbase  = Minput + r x F            (r: base centre -> load point;
                                         load above base has r_y < 0)
   Soil pressure is solved as a compression-only linear plane over the
   contact polygon (uniaxial AND biaxial partial contact), enforcing
   force + both moment equilibria; no tension is clipped away silently.
   Missing input (absent core field, or a blank/null component inside a
   supplied load case) is NOT zero: affected combinations are excluded
   and the result is marked NOT_VERIFIED, never PASS.
   ACI 318-19 / ASCE 7-16 factors; SBC NOT claimed.
   Unsupported/missing input => NOT_VERIFIED, never PASS.
   Settlement and groundwater are NOT computed by this engine. They are
   explicit NOT_VERIFIED checks (not performed) and block an Overall
   PASS until the engineer attests an external verification WITH a
   reference (settlementVerifiedByEngineer + settlementVerificationRef,
   likewise groundwater). result.computedOverall is the verdict of the
   checks actually computed; PASS there alone is never a complete
   Overall PASS. MANUAL dimensions are fixed: Calculate never changes
   them; correctDimensions() only returns a separate suggestion.
   Numerals: Arabic-Indic (U+0660-0669), Extended Arabic-Indic
   (U+06F0-06F9), Arabic decimal separator U+066B / Arabic comma U+060C
   and thousands separator U+066C in string inputs are normalised to
   Latin digits / "." before any calculation; display is the UI's job
   (Latin digits, en-US grouping).
   AUTO: default maximum plan size is 4000 mm (AUTO_DEFAULT_MAX_MM),
   announced in the result (result.auto) and notes. The engine never
   enlarges silently beyond the cap to force a pass: if no candidate
   within the cap is accepted and a hard check fails, the verdict is
   an explicit FAIL (check "autoLimit") with the required bearing
   area shown. Raising the cap is the user's explicit autoMaxMm. */
(function (root) {
"use strict";
const EPS = 1e-9;
const LOAD_CASES = ["SEIS_L","SEIS_R","DL","LR","CL","WL1","WL2","WR1","WR2","WE1","WE2","T1","T2","LL"];
const AMBIGUOUS = ["SEIS_L","SEIS_R","WL1","WL2","WR1","WR2","WE1","WE2","T1","T2"];
const COMPS = ["fx","fy","fz","mx","my","mz"];
const PASS="PASS", FAIL="FAIL", NOT_VERIFIED="NOT_VERIFIED", NA="NA";
const AUTO_DEFAULT_MAX_MM=4000;

/* Normalise Arabic-Indic / Extended Arabic-Indic digits and Arabic
   decimal/thousands separators to Latin form. Length-preserving for
   digits and the decimal separator, so a UI caret stays put. */
function normalizeDigits(v){
 if(typeof v!=="string")return v;
 return v.replace(/[\u0660-\u0669]/g,d=>String(d.charCodeAt(0)-0x0660))
         .replace(/[\u06F0-\u06F9]/g,d=>String(d.charCodeAt(0)-0x06F0))
         .replace(/\u066B/g,".").replace(/\u060C/g,".")
         .replace(/\u066C/g,"").replace(/\u2212/g,"-")
         .replace(/[\s\u00A0]/g,"");}
/* Parse a possibly Arabic-digit numeric string. Blank => null (missing,
   not zero); unparseable => NaN so validation rejects it explicitly.
   A lone western comma is a decimal comma; "1,858.5" keeps its dot. */
function parseNumber(v){
 if(typeof v==="number"||v===null||v===undefined)return v;
 if(typeof v!=="string")return v;
 let t=normalizeDigits(v.trim());
 if(t==="")return null;
 if(t.includes(".")&&t.includes(","))t=t.replace(/,/g,"");
 else t=t.replace(/,/g,".");
 return Number(t);}

function defaultCombinations(){return [
 {id:"SLS1 D+L",level:"SLS",factors:{DL:1,CL:1,LL:1}},
 {id:"SLS2 D+Lr",level:"SLS",factors:{DL:1,CL:1,LR:1}},
 {id:"SLS3 D only (min)",level:"SLS",factors:{DL:1,CL:1}},
 {id:"ULS1 1.4D",level:"ULS",factors:{DL:1.4,CL:1.4}},
 {id:"ULS2 1.2D+1.6L+0.5Lr",level:"ULS",factors:{DL:1.2,CL:1.2,LL:1.6,LR:0.5}},
 {id:"ULS3 1.2D+1.6Lr+0.5L",level:"ULS",factors:{DL:1.2,CL:1.2,LR:1.6,LL:0.5}},
 {id:"ULS4 0.9D (uplift)",level:"ULS",factors:{DL:0.9,CL:0.9}}];}

const DEFAULTS={schemaVersion:1,name:"Untitled footing",mode:"MANUAL",loads:{},combinations:[],
 clConfirmedDeadType:false,bMm:2500,lMm:2500,hMm:500,pedestalBMm:650,pedestalLMm:650,
 pedestalOffsetXMm:0,pedestalOffsetZMm:0,coverMm:75,barDiaXMm:16,barDiaZMm:16,
 qaKpa:170,pressureBasis:"GROSS",foundingDepthMm:1000,gammaSoilKnM3:18,gammaConcreteKnM3:24,
 frictionMu:0.45,requiredFsSliding:1.5,requiredFsOverturning:1.5,allowPartialContact:false,
 fcMpa:30,fyMpa:410,lambdaConcrete:1,
 /* optional extensions (absent in older files => defaults, not a gap):
    includeSelfWeight/includeBackfill: add footing/backfill weight in SLS;
    centralWeightKn: extra given central weight (kN) added once in SLS;
    loadPointMm {x,y,z}: r from base centre to load point, Y down
      (null => top of footing at pedestal offset, r=[ox,-h,oz]);
    effectiveDepthMm: explicit d both directions (null => from cover/bars);
    auto*: AUTO search bounds/step/square-only/criterion. A combination may
    carry atBase:true (resultant already at base: no r x F transfer) and/or
    includeWeights:false (no footing/backfill/central weight added) —
    together these are the PRECOMBINED mode. */
 includeSelfWeight:true,includeBackfill:true,centralWeightKn:0,loadPointMm:null,
 effectiveDepthMm:null,autoSquareOnly:false,autoMinMm:null,autoMaxMm:AUTO_DEFAULT_MAX_MM,
 autoStepMm:100,autoCriterion:"ALL_CHECKS",
 settlementVerifiedByEngineer:false,settlementVerificationRef:"",
 groundwaterVerifiedByEngineer:false,groundwaterVerificationRef:"",
 codeBasis:"ACI 318-19 / ASCE 7-16 load factors (review; SBC edition to be confirmed by engineer)"};
const CORE_KEYS=["mode","loads","clConfirmedDeadType","bMm","lMm","hMm","pedestalBMm",
 "pedestalLMm","pedestalOffsetXMm","pedestalOffsetZMm","coverMm","barDiaXMm","barDiaZMm",
 "qaKpa","pressureBasis","foundingDepthMm","gammaSoilKnM3","gammaConcreteKnM3","frictionMu",
 "requiredFsSliding","requiredFsOverturning","allowPartialContact","fcMpa","fyMpa","lambdaConcrete"];

function missingComponents(raw){
 const out=[];
 if(!raw||typeof raw!=="object"||Array.isArray(raw))return["project (not an object)"];
 for(const c in (raw.loads||{})){
  const v=raw.loads[c];
  if(!v||typeof v!=="object"||Array.isArray(v)){out.push(c+" (load case is not an object)");continue;}
  for(const k of COMPS)
   if(!(k in v)||v[k]===null||v[k]===undefined||v[k]==="")
    out.push(c+"."+k);
 }
 return out;}
function isNum(v){return (typeof v==="number"&&isFinite(v))
 ||(typeof v==="string"&&v.trim()!==""&&isFinite(Number(normalizeDigits(v.trim()).replace(/,/g,"."))));}

const NUMERIC_KEYS=["bMm","lMm","hMm","pedestalBMm","pedestalLMm","pedestalOffsetXMm",
 "pedestalOffsetZMm","coverMm","barDiaXMm","barDiaZMm","qaKpa","foundingDepthMm",
 "gammaSoilKnM3","gammaConcreteKnM3","frictionMu","requiredFsSliding",
 "requiredFsOverturning","fcMpa","fyMpa","lambdaConcrete","centralWeightKn",
 "effectiveDepthMm","autoMinMm","autoMaxMm","autoStepMm"];
function normalize(raw){if(!raw||typeof raw!=="object"||Array.isArray(raw))raw={_invalid:raw};
 const p=Object.assign({},DEFAULTS);const gaps=[];
 if("_invalid" in raw)gaps.push("project JSON must be an object");
 for(const k in DEFAULTS)if(k in raw)p[k]=raw[k];
 for(const k of NUMERIC_KEYS)if(typeof p[k]==="string")p[k]=parseNumber(p[k]);
 if(raw.loads&&typeof raw.loads==="object"&&!Array.isArray(raw.loads)){p.loads={};
  for(const c in raw.loads){const v=raw.loads[c];
   if(!v||typeof v!=="object"||Array.isArray(v)){p.loads[c]=v;continue;}
   p.loads[c]={};
   for(const k of COMPS)if(k in v)p.loads[c][k]=typeof v[k]==="string"?parseNumber(v[k]):v[k];}}
 else if("loads" in raw)p.loads=raw.loads;
 if(raw.loadPointMm&&typeof raw.loadPointMm==="object"&&!Array.isArray(raw.loadPointMm)){p.loadPointMm={};
  for(const k of["x","y","z"])p.loadPointMm[k]=typeof raw.loadPointMm[k]==="string"
   ?parseNumber(raw.loadPointMm[k]):raw.loadPointMm[k];}
 if(Array.isArray(raw.combinations))p.combinations=raw.combinations.map(c=>{
  if(!c||typeof c!=="object"||!c.factors||typeof c.factors!=="object")return c;const f={};
  for(const k in c.factors)f[k]=typeof c.factors[k]==="string"?parseNumber(c.factors[k]):c.factors[k];
  return Object.assign({},c,{factors:f});});
 for(const k of CORE_KEYS)if(!(k in raw))
  gaps.push("missing '"+k+"' — engine default "+JSON.stringify(DEFAULTS[k])+" assumed for indicative numbers only; result NOT VERIFIED");
 for(const c in (raw.loads||{})) if(!LOAD_CASES.includes(c)) gaps.push("unknown load case '"+c+"'");
 if(!raw.loads||!Object.keys(raw.loads).length) gaps.push("no load cases supplied");
 for(const m of missingComponents(raw))
  gaps.push("missing load component '"+m+"' (blank is not zero) — combinations using it are not evaluated");
 return [p,gaps];}

function loadVec(p,c){const v0=(p.loads||{})[c];const v=(v0&&typeof v0==="object")?v0:{};const r={};
 for(const k of COMPS)r[k]=isNum(v[k])?Number(parseNumber(v[k])):0;return r;}
const isZero=v=>COMPS.every(k=>Math.abs(v[k])<=EPS);
function combine(p,combo){const r={fx:0,fy:0,fz:0,mx:0,my:0,mz:0};
 for(const name in (combo.factors||{})){if(LOAD_CASES.includes(name)&&isNum(combo.factors[name])){
  const v=loadVec(p,name),f=Number(parseNumber(combo.factors[name]));
  for(const k in r)r[k]+=v[k]*f;}}return r;}
function comboMissing(p,combo,missing){
 const bad=[];
 for(const name in (combo.factors||{})){
  if(!isNum(combo.factors[name])){bad.push("invalid factor for '"+name+"' (not a number)");continue;}
  if(!Number(parseNumber(combo.factors[name])))continue;
  if(!LOAD_CASES.includes(name)){bad.push("unknown load case '"+name+"'");continue;}
  for(const m of missing)if(m.startsWith(name+"."))bad.push(m);
 }
 return bad;}

function validate(p){const e=[];const pos=(n,v)=>{if(!isNum(v)||Number(parseNumber(v))<=0)e.push(n+" must be a number > 0 (blank is not zero)");};
 if(p.mode!=="MANUAL"&&p.mode!=="AUTO")e.push("mode must be MANUAL or AUTO");
 if(p.pressureBasis!=="GROSS"&&p.pressureBasis!=="NET")e.push("pressureBasis must be GROSS or NET");
 if(p.autoCriterion!=="ALL_CHECKS"&&p.autoCriterion!=="BEARING_ONLY")
  e.push("autoCriterion must be ALL_CHECKS or BEARING_ONLY, not "+JSON.stringify(p.autoCriterion));
 for(const k of["settlementVerificationRef","groundwaterVerificationRef"])
  if(k in p&&typeof p[k]!=="string")e.push(k+" must be a text reference, not "+JSON.stringify(p[k]));
 for(const k of["clConfirmedDeadType","allowPartialContact","includeSelfWeight","includeBackfill","autoSquareOnly","settlementVerifiedByEngineer","groundwaterVerifiedByEngineer"])
  if(k in p&&typeof p[k]!=="boolean")e.push(k+" must be true/false, not "+JSON.stringify(p[k]));
 /* Required numerics: null/blank invalid, never zero (r3 #2). */
 for(const k of NUMERIC_KEYS){
  const optional=["effectiveDepthMm","autoMinMm","autoMaxMm"].includes(k);
  if(optional){if(p[k]!==null&&p[k]!==undefined&&!isNum(p[k]))e.push(k+" is not a valid number");}
  else if(!isNum(p[k]))e.push(k+" must be a number (blank is not zero)");}
 for(const k of["gammaSoilKnM3","gammaConcreteKnM3"])
  if(isNum(p[k])&&Number(p[k])<0)e.push(k+" must be >= 0 (negative density is invalid)");
 /* Zero density with weight ENABLED deletes a permanent load and can
    flip FAIL to PASS (follow-up #1): >0 while used; exclude via the
    include option. Soil density also feeds the NET overburden. */
 if(p.includeSelfWeight!==false&&isNum(p.gammaConcreteKnM3)&&Number(p.gammaConcreteKnM3)===0)
  e.push("gammaConcreteKnM3 must be > 0 while includeSelfWeight is enabled (zero density deletes footing weight; set includeSelfWeight=false to exclude it)");
 if((p.includeBackfill!==false||p.pressureBasis==="NET")&&isNum(p.gammaSoilKnM3)&&Number(p.gammaSoilKnM3)===0)
  e.push("gammaSoilKnM3 must be > 0 while includeBackfill is enabled or pressureBasis is NET (zero density deletes backfill/overburden; set includeBackfill=false to exclude backfill weight)");
 for(const k of["requiredFsSliding","requiredFsOverturning"])
  if(isNum(p[k])&&Number(p[k])<=0)e.push(k+" must be a number > 0");
 if(p.loads===null||typeof p.loads!=="object"||Array.isArray(p.loads))e.push("loads must be an object of load cases");
 if(p.combinations!==null&&p.combinations!==undefined&&!Array.isArray(p.combinations))e.push("combinations must be a list of objects");
 else for(const c of p.combinations||[]){
  if(!c||typeof c!=="object"||Array.isArray(c)){e.push("each combination must be an object");continue;}
  if(c.level!=="SLS"&&c.level!=="ULS")e.push("each combination needs level SLS or ULS");
  if(!c.id)e.push("each combination needs an id");
  if(!c.factors||typeof c.factors!=="object"||Array.isArray(c.factors)){e.push("each combination needs a factors object");continue;}
  for(const n in c.factors){if(!LOAD_CASES.includes(n))e.push("unknown load case in combination: "+n);
   if(!isNum(c.factors[n]))e.push("combination factor "+n+" is not a number: "+JSON.stringify(c.factors[n]));}
  for(const k of["atBase","precombined","includeWeights"])
   if(k in c&&typeof c[k]!=="boolean")e.push("combination "+k+" must be true/false, not "+JSON.stringify(c[k]));}
 [["B","bMm"],["L","lMm"],["h","hMm"],["pedestal B","pedestalBMm"],["pedestal L","pedestalLMm"],
  ["qa","qaKpa"],["f'c","fcMpa"],["fy","fyMpa"],
  ["bottom bar diameter X (barDiaXMm)","barDiaXMm"],["bottom bar diameter Z (barDiaZMm)","barDiaZMm"]].forEach(([n,k])=>pos(n,p[k]));
 if(!isNum(p.coverMm)||Number(p.coverMm)<0)e.push("cover must be a number >= 0");
 if(!isNum(p.lambdaConcrete)||Number(p.lambdaConcrete)<=0)e.push("lambdaConcrete must be a number > 0");
 if(p.pedestalBMm>p.bMm)e.push("pedestal B exceeds footing B");
 if(p.pedestalLMm>p.lMm)e.push("pedestal L exceeds footing L");
 if(Math.abs(p.pedestalOffsetXMm)+p.pedestalBMm/2>p.bMm/2)e.push("pedestal offset X puts pedestal outside footing");
 if(Math.abs(p.pedestalOffsetZMm)+p.pedestalLMm/2>p.lMm/2)e.push("pedestal offset Z puts pedestal outside footing");
 const dMin=p.effectiveDepthMm!=null?Number(p.effectiveDepthMm)
  :p.hMm-p.coverMm-Math.max(p.barDiaXMm,p.barDiaZMm)*1.5;
 if(!(dMin>50))e.push("effective depth too small (h/cover/bar diameters)");
 if(p.effectiveDepthMm!=null&&Number(p.effectiveDepthMm)>=Number(p.hMm))
  e.push("effectiveDepthMm must be < hMm");
 if(!isNum(p.frictionMu)||Number(p.frictionMu)<0)e.push("friction coefficient must be a number >= 0");
 for(const[k,n]of[["autoMinMm","AUTO min size"],["autoMaxMm","AUTO max size"],["autoStepMm","AUTO step"]])
  if(p[k]!==null&&p[k]!==undefined&&(!isNum(p[k])||Number(p[k])<=0))
   e.push(n+" must be a number > 0 (blank AUTO max = default "+AUTO_DEFAULT_MAX_MM+" mm)");
 if(p.autoMinMm!=null&&p.autoMaxMm!=null&&Number(p.autoMinMm)>Number(p.autoMaxMm))
  e.push("AUTO min size exceeds AUTO max size");
 if(!isNum(p.foundingDepthMm)||Number(p.foundingDepthMm)<0)e.push("founding depth must be a number >= 0");
 if(p.loadPointMm!=null){
  if(typeof p.loadPointMm!=="object"||Array.isArray(p.loadPointMm))e.push("loadPointMm must be an object {x,y,z} or null");
  else for(const k of["x","y","z"])
   if(!isNum(p.loadPointMm[k]))
    e.push("loadPointMm."+k+" is missing (give all of x,y,z or none)");}
 for(const k in (p.loads&&typeof p.loads==="object"?p.loads:{})){
  if(!LOAD_CASES.includes(k))e.push("unknown load case "+k);
  const v=p.loads[k];
  if(!v||typeof v!=="object"||Array.isArray(v)){e.push("load case "+k+" must be an object");continue;}
  for(const c of COMPS)if(c in v&&v[c]!==null&&v[c]!==""&&!isNum(v[c]))
   e.push("non-numeric load in "+k+"."+c+": "+JSON.stringify(v[c]));}
 return e;}

const footingWeight=(p,b,l,h)=>b*l*h*p.gammaConcreteKnM3;
function backfillWeight(p,b,l,h){const depth=Math.max(0,p.foundingDepthMm/1000-h);
 const area=Math.max(0,b*l-(p.pedestalBMm/1000)*(p.pedestalLMm/1000));
 return area*depth*p.gammaSoilKnM3;}
function weightsKn(p,b,l,h,combo){
 /* Permanent weight takes the combination DEAD factor (0.6D+W => 0.6),
    review r2 #4; no dead case => factor 1.0 (given-weights case ST-03). */
 if(combo&&combo.includeWeights===false)return 0;
 let w=Number(p.centralWeightKn||0);
 if(p.includeSelfWeight!==false)w+=footingWeight(p,b,l,h);
 if(p.includeBackfill!==false)w+=backfillWeight(p,b,l,h);
 if(!combo)return w;
 const f=combo.factors||{},dead=("DL" in f)?f.DL:f.CL;
 return isNum(dead)?w*Number(parseNumber(dead)):w;}

/* Transfer a combined load vector to the footing base centre.
   Mbase = M + r x F, Y down. Default r = [pedestalOffsetX, -h, pedestalOffsetZ]
   (load at top of footing). combo.atBase / combo.precombined => r = 0.
   includeWeights=false (ULS net pressure, or PRECOMBINED) adds no weight. */
function toBase(v,p,b,l,h,combo,includeWeights){
 const atBase=!!(combo&&(combo.atBase===true||combo.precombined===true));
 const r=atBase?[0,0,0]
  :(p.loadPointMm?[Number(p.loadPointMm.x)/1000,Number(p.loadPointMm.y)/1000,Number(p.loadPointMm.z)/1000]
                 :[p.pedestalOffsetXMm/1000,-h,p.pedestalOffsetZMm/1000]);
 const cx=r[1]*v.fz-r[2]*v.fy, cy=r[2]*v.fx-r[0]*v.fz, cz=r[0]*v.fy-r[1]*v.fx;
 const w=includeWeights?weightsKn(p,b,l,h,combo):0;
 const n=v.fy+w, mx=v.mx+cx, my=v.my+cy, mz=v.mz+cz;
 return {n,fx:v.fx,fy:v.fy,fz:v.fz,mx,my,mz,weightsKn:w,r,
  ex:n>EPS?mz/n:0, ez:n>EPS?-mx/n:0, hKn:Math.hypot(v.fx,v.fz)};}

/* ---- compression-only linear soil pressure over a rectangle ---- */
function clipHalf(poly,a,bx,cz){ /* keep a+bx*x+cz*z >= 0 */
 const out=[];
 for(let i=0;i<poly.length;i++){
  const cur=poly[i],nxt=poly[(i+1)%poly.length];
  const fc=a+bx*cur[0]+cz*cur[1], fn=a+bx*nxt[0]+cz*nxt[1];
  if(fc>=-1e-12)out.push(cur);
  if((fc>0&&fn<0)||(fc<0&&fn>0)){
   const t=fc/(fc-fn);
   out.push([cur[0]+t*(nxt[0]-cur[0]),cur[1]+t*(nxt[1]-cur[1])]);}}
 return out;}
function polyArea(poly){let s=0;
 for(let i=0;i<poly.length;i++){const c=poly[i],n=poly[(i+1)%poly.length];
  s+=c[0]*n[1]-n[0]*c[1];}return s/2;}
/* Integrate q(x,z)=a+bx*x+cz*z times lever (l0+lx*x+lz*z) over polygon.
   Exact via fan triangulation + barycentric monomial integrals. */
function integrateQ(poly,a,bx,cz,l0,lx,lz){
 if(poly.length<3)return 0;
 let total=0;
 const qAt=pt=>a+bx*pt[0]+cz*pt[1], lAt=pt=>l0+lx*pt[0]+lz*pt[1];
 for(let i=1;i+1<poly.length;i++){
  const tri=[poly[0],poly[i],poly[i+1]];
  const area=polyArea(tri); if(Math.abs(area)<1e-15)continue;
  const q=tri.map(qAt),lv=tri.map(lAt);
  /* ∫(Σ qi λi)(Σ lj λj) = A/12[(Σq)(Σl)+Σ qi li] */
  total+=area/12*((q[0]+q[1]+q[2])*(lv[0]+lv[1]+lv[2])
                   +(q[0]*lv[0]+q[1]*lv[1]+q[2]*lv[2]));}
 return total;}
function rectPoly(b,l){return [[-b/2,-l/2],[b/2,-l/2],[b/2,l/2],[-b/2,l/2]];}
function cornerLabel(x,z,b,l){
 const sx=Math.abs(Math.abs(x)-b/2)<1e-9?(x>0?"+X":"-X"):"";
 const sz=Math.abs(Math.abs(z)-l/2)<1e-9?(z>0?"+Z":"-Z"):"";
 if(sx&&sz)return sx+","+sz;
 if(sx)return sx+" edge"; if(sz)return sz+" edge"; return "interior";}

/* Solve q>=0 plane with ∫q=N, ∫x·q=Mz, ∫z·q=-Mx over B(x) by L(z). */
function solvePressure(N,Mx,Mz,b,l){
 const A=b*l;
 if(N<-EPS)return{status:"UPLIFT",supported:true,n:N,qmax:null,qmin:null,
  contactAreaM2:0,contactPct:0,partial:true,corners:null,plane:null,polygon:[],
  reason:"Net uplift N="+N.toFixed(3)+" kN < 0 — no contact pressure; abs(N) is never used."};
 if(N<=EPS)return{status:"LIMIT",supported:true,n:N,qmax:null,qmin:null,
  contactAreaM2:0,contactPct:0,partial:true,corners:null,plane:null,polygon:[],
  reason:"Limit equilibrium N≈0 — no positive contact pressure; not a pass."};
 const cx=Mz/N, cz=-Mx/N;
 if(Math.abs(cx)>=b/2-1e-12||Math.abs(cz)>=l/2-1e-12)
  return{status:"OVERTURNING",supported:true,n:N,qmax:null,qmin:0,
   contactAreaM2:0,contactPct:0,partial:true,corners:null,plane:null,polygon:[],
   centroid:{x:cx,z:cz},
   reason:"Resultant at/outside footing edge (ex="+cx.toFixed(3)+" m, ez="+cz.toFixed(3)
    +" m) — no finite distributed pressure equilibrates it; overturning."};
 const rect=rectPoly(b,l);
 const resid=u=>{
  const poly=clipHalf(rect,u[0],u[1],u[2]);
  return [integrateQ(poly,u[0],u[1],u[2],1,0,0)-N,
          integrateQ(poly,u[0],u[1],u[2],0,1,0)-Mz,
          integrateQ(poly,u[0],u[1],u[2],0,0,1)+Mx];};
 let u=[N/A,12*Mz/(l*b*b*b),-12*Mx/(b*l*l*l)];
 let f=resid(u), norm=Math.hypot(f[0],f[1],f[2]);
 const tol=1e-9*Math.max(1,N,Math.abs(Mx),Math.abs(Mz));
 for(let iter=0;iter<80&&norm>tol;iter++){
  const J=[[0,0,0],[0,0,0],[0,0,0]];
  for(let j=0;j<3;j++){
   const step=Math.max(Math.abs(u[j]),1)*1e-6;
   const u2=u.slice();u2[j]+=step;
   const f2=resid(u2);
   for(let i=0;i<3;i++)J[i][j]=(f2[i]-f[i])/step;}
  /* solve J d = -f (Gaussian elimination with partial pivoting) */
  const M=J.map((row,i)=>row.concat([-f[i]]));
  let singular=false;
  for(let col=0;col<3;col++){
   let piv=col;
   for(let r2=col+1;r2<3;r2++)if(Math.abs(M[r2][col])>Math.abs(M[piv][col]))piv=r2;
   if(Math.abs(M[piv][col])<1e-14){singular=true;break;}
   [M[col],M[piv]]=[M[piv],M[col]];
   for(let r2=0;r2<3;r2++){if(r2===col)continue;
    const k=M[r2][col]/M[col][col];
    for(let c2=col;c2<4;c2++)M[r2][c2]-=k*M[col][c2];}}
  if(singular)break;
  const d=[M[0][3]/M[0][0],M[1][3]/M[1][1],M[2][3]/M[2][2]];
  let t=1,improved=false;
  for(let ls=0;ls<40;ls++){
   const u2=u.map((x,i)=>x+t*d[i]);
   const f2=resid(u2), n2=Math.hypot(f2[0],f2[1],f2[2]);
   if(isFinite(n2)&&n2<norm){u=u2;f=f2;norm=n2;improved=true;break;}
   t/=2;}
  if(!improved)break;}
 if(norm>Math.max(tol,1e-6*Math.max(1,N)))
  return{status:"NOT_VERIFIED",supported:false,n:N,qmax:null,qmin:null,
   contactAreaM2:null,contactPct:null,partial:true,corners:null,plane:null,polygon:[],
   centroid:{x:cx,z:cz},residual:norm,
   reason:"Compression-only pressure solver did not converge (residual "+norm.toExponential(2)+"); pressure NOT VERIFIED, not invented."};
 const[a,bx,cz2]=u;
 const poly=clipHalf(rect,a,bx,cz2);
 const contact=Math.abs(polyArea(poly));
 const qAt=(x,z)=>a+bx*x+cz2*z;
 const corners={"+X,+Z":Math.max(0,qAt(b/2,l/2)),"+X,-Z":Math.max(0,qAt(b/2,-l/2)),
  "-X,+Z":Math.max(0,qAt(-b/2,l/2)),"-X,-Z":Math.max(0,qAt(-b/2,-l/2))};
 /* full-contact trial plane (diagnostic only; never the design pressure
    when it shows tension) */
 const tA=N/A,tBx=12*Mz/(l*b*b*b),tCz=-12*Mx/(b*l*l*l);
 const tAt=(x,z)=>tA+tBx*x+tCz*z;
 const trialCorners={"+X,+Z":tAt(b/2,l/2),"+X,-Z":tAt(b/2,-l/2),
  "-X,+Z":tAt(-b/2,l/2),"-X,-Z":tAt(-b/2,-l/2)};
 let qmax=-Infinity;const maxPts=[];
 for(const pt of poly){const q=qAt(pt[0],pt[1]);
  if(q>qmax+1e-9){qmax=q;maxPts.length=0;maxPts.push(pt);}
  else if(Math.abs(q-qmax)<=1e-9)maxPts.push(pt);}
 let qmaxAt=maxPts.length?cornerLabel(maxPts[0][0],maxPts[0][1],b,l):null;
 if(Math.abs(bx)<1e-12&&Math.abs(cz2)<1e-12)qmaxAt="uniform";
 if(maxPts.length>1){
  if(maxPts.every(pt=>Math.abs(pt[0]-b/2)<1e-9))qmaxAt="+X edge";
  else if(maxPts.every(pt=>Math.abs(pt[0]+b/2)<1e-9))qmaxAt="-X edge";
  else if(maxPts.every(pt=>Math.abs(pt[1]-l/2)<1e-9))qmaxAt="+Z edge";
  else if(maxPts.every(pt=>Math.abs(pt[1]+l/2)<1e-9))qmaxAt="-Z edge";}
 const intQ=integrateQ(poly,a,bx,cz2,1,0,0);
 const cent={x:integrateQ(poly,a,bx,cz2,0,1,0)/intQ,
             z:integrateQ(poly,a,bx,cz2,0,0,1)/intQ};
 return{status:contact<A-1e-9?"PARTIAL":"FULL",supported:true,n:N,
  qmax,qmin:Math.min(corners["+X,+Z"],corners["+X,-Z"],corners["-X,+Z"],corners["-X,-Z"]),
  trialQmin:Math.min(trialCorners["+X,+Z"],trialCorners["+X,-Z"],trialCorners["-X,+Z"],trialCorners["-X,-Z"]),
  corners,trialCorners,qmaxAt,contactAreaM2:contact,contactPct:100*contact/A,
  partial:contact<A-1e-9,plane:{a,bx,cz:cz2},polygon:poly,centroid:cent,
  equilibrium:{n:intQ,mx:-integrateQ(poly,a,bx,cz2,0,0,1),
               mz:integrateQ(poly,a,bx,cz2,0,1,0),residual:norm},
  reason:contact<A-1e-9?"Partial contact solved compression-only (equilibrium enforced)."
                        :"Full contact."};}

/* Back-compat wrapper: [qmax,qmin,partial,supported] from eccentricities. */
function soilPressure(pKn,ex,ez,b,l){
 const s=solvePressure(pKn,-ez*pKn,ex*pKn,b,l);
 if(!s.supported)return[NaN,NaN,true,false];
 if(s.qmax===null)return[s.status==="OVERTURNING"?Infinity:0,s.qmin??0,true,true];
 return[s.qmax,s.qmin,s.partial,true];}

const chk=(id,title,status,demand,capacity,unit,combination,reason)=>(
 {id,title,status,demand:demand??null,capacity:capacity??null,unit:unit||"",
  combination:combination||"",reason:reason||""});

/* Flexural capacity of a strip with GIVEN steel (independent check helper).
   Rectangular stress block 0.85 f'c; phi may be imposed (validation) or
   derived from epsilon_t per ACI 318-19 Table 21.2.2 (tied section). */
function flexureCapacity(o){
 const b=o.widthMm,d=o.dMm,fc=o.fcMpa,fy=o.fyMpa,as=o.asMm2;
 const beta1=fc<=28?0.85:Math.max(0.65,0.85-0.05*(fc-28)/7);
 /* Strain compatibility (r3 #7): fs<fy below yield; Es=200000 MPa. */
 const Es=200000,resid=c=>0.85*fc*b*beta1*c-as*Math.min(fy,Es*0.003*(d-c)/c);
 let lo=1e-9,hi=Math.max(d*10,1);
 for(let i=0;i<200;i++){const mid=(lo+hi)/2;if(resid(mid)<0)lo=mid;else hi=mid;}
 const c=(lo+hi)/2,a=beta1*c,et=0.003*(d-c)/c,fs=Math.min(fy,Es*et);
 const phiCode=et>=0.005?0.9:(et<=0.002?0.65:0.65+(et-0.002)*(0.25/0.003));
 const phi=o.phi!=null?o.phi:phiCode;
 const mn=as*fs*(d-a/2)/1e6;
 return{aMm:a,cMm:c,beta1,epsilonT:et,fsMpa:fs,esMpa:Es,phi,phiCode,mnKnM:mn,phiMnKnM:phi*mn,
  utilization:o.muKnM!=null?o.muKnM/(phi*mn):null};}

function designFlexure(p,mu,widthMm,dMm,hMm,cantileverMm,direction,minAsExtraMm2){
 const phi=0.9, rn=mu*1e6/(phi*widthMm*dMm*dMm), disc=1-2*rn/(0.85*p.fcMpa);
 const asFlex=disc<0?Infinity:(0.85*p.fcMpa/p.fyMpa)*(1-Math.sqrt(disc))*widthMm*dMm;
 const rhoMin=Math.max(0.0014,0.0018*420/p.fyMpa); /* ACI 318-19 24.4.3.2 */
 const asMin=rhoMin*widthMm*hMm, asShear=minAsExtraMm2||0;
 const asReq=Math.max(asFlex,asMin,asShear);
 for(const dia of[12,14,16,18,20,22,25]){
  const area=Math.PI*dia*dia/4;
  let count=Math.max(2,Math.ceil(asReq/area));
  count=Math.max(count,Math.ceil((widthMm-2*p.coverMm)/450)+1);
  /* phi from epsilon_t, not fixed 0.9 (review r2 #6): add bars until
     phi*Mn >= Mu or spacing forbids it (then try a larger diameter). */
  let cap=null,spacing=0;
  for(let i=0;i<500;i++){
   cap=flexureCapacity({widthMm,dMm,fcMpa:p.fcMpa,fyMpa:p.fyMpa,asMm2:count*area,muKnM:mu});
   spacing=count>1?(widthMm-2*p.coverMm-dia)/(count-1):widthMm;
   if(cap.phiMnKnM>=mu||!isFinite(asFlex))break;
   if(spacing<Math.max(75,1.5*dia))break;
   count++;}
  if(spacing<Math.max(75,1.5*dia))continue;
  if(isFinite(asFlex)&&cap.phiMnKnM<mu)continue;
  const cb=Math.min(p.coverMm+dia/2,spacing/2); /* ACI 318-19 25.4.2.3 */
  const psiS=dia<=19?0.8:1.0;
  const ld=Math.max(300,psiS*(p.fyMpa/(1.1*p.lambdaConcrete*Math.sqrt(p.fcMpa)))*dia/Math.min(2.5,cb/dia));
  return{direction,face:"BOTTOM",asRequiredMm2:Math.max(asFlex,asMin),
   asRequiredForShearMm2:asShear,asProvidedMm2:count*area,
   barDiaMm:dia,barCount:count,spacingMm:spacing,developmentLengthMm:ld,cbMm:cb,rhoMin,
   availableLengthMm:cantileverMm-p.coverMm,
   phi:cap.phi,epsilonT:cap.epsilonT,phiMnKnM:cap.phiMnKnM,
   status:(isFinite(asFlex)&&count*area>=asReq&&cap.phiMnKnM>=mu)?PASS:FAIL,
   note:asShear>Math.max(asFlex,asMin)
    ?"Steel increased so rho_w satisfies one-way shear (ACI Table 22.5.5.1(c))."
    :asMin>asFlex?"Minimum steel governs.":"Flexural steel governs."};}
 return{direction,face:"BOTTOM",asRequiredMm2:Math.max(asFlex,asMin),
  asRequiredForShearMm2:asShear,asProvidedMm2:0,barDiaMm:0,barCount:0,
  spacingMm:0,developmentLengthMm:0,availableLengthMm:cantileverMm-p.coverMm,status:FAIL,
  note:"No bar arrangement satisfies spacing limits — increase thickness/plan."};}

function evaluate(p,bMm,lMm,hMm,combos,trials,missing,gapsCore){
 const b=bMm/1000,l=lMm/1000,h=hMm/1000,checks=[],notes=[];
 missing=missing||[];gapsCore=gapsCore||[];
 const complete=[],incomplete=[];
 for(const c of combos){
  const bad=comboMissing(p,c,missing);
  if(bad.length)incomplete.push({combo:c,bad});else complete.push(c);}
 const sls=complete.filter(c=>c.level==="SLS"),uls=complete.filter(c=>c.level==="ULS");
 /* Coverage per LEVEL (r3 #1): SLS inclusion does not cover ULS. */
 const covered={SLS:new Set(),ULS:new Set()};
 combos.forEach(c=>{if(covered[c.level])Object.keys(c.factors||{}).forEach(k=>{
  if(isNum(c.factors[k])&&Number(parseNumber(c.factors[k]))!==0)covered[c.level].add(k);});});
 const uncovered=[];
 for(const c of LOAD_CASES)if(!isZero(loadVec(p,c)))
  for(const lvl of["SLS","ULS"])if(!covered[lvl].has(c))uncovered.push(c+" ("+lvl+")");
 const clIssue=!isZero(loadVec(p,"CL"))&&!p.clConfirmedDeadType;
 if(uncovered.length)checks.push(chk("coverage","Load combination coverage",NOT_VERIFIED,null,null,"","",
  "Non-zero "+uncovered.join(", ")+" not covered at that level by any combination; meaning/concurrency not assumed. Add explicit SLS and ULS combinations."));
 else if(clIssue)checks.push(chk("coverage","Load combination coverage",NOT_VERIFIED,null,null,"","",
  "CL is non-zero but not confirmed as dead-type; default factors treat it as dead-type only under that assumption."));
 else checks.push(chk("coverage","Load combination coverage",PASS,null,null,"","",
  "All non-zero cases covered at both SLS and ULS levels."));
 if(incomplete.length||gapsCore.length)
  checks.push(chk("inputCompleteness","Input completeness",NOT_VERIFIED,null,null,"","",
   [incomplete.length?"Combinations not evaluated (missing input, blank ≠ zero): "
     +incomplete.map(x=>x.combo.id+" ["+x.bad.join(", ")+"]").join("; "):"",
    gapsCore.length?"Missing core fields assumed for indicative numbers only: "+gapsCore.join(", "):""]
    .filter(Boolean).join(" ")));
 if(!sls.length||!uls.length)checks.push(chk("combos","SLS/ULS combinations present",NOT_VERIFIED,
  null,null,"","","Both SLS and ULS combinations are required ("
  +sls.length+" SLS, "+uls.length+" ULS evaluated)."));

 const combinationResults=[];
 const overburden=p.gammaSoilKnM3*(p.foundingDepthMm/1000);
 let worstQmax=-Infinity,worstQcombo="",worstQmin=Infinity,bearingBlocked=null;
 let partialSeen=false,upliftSeen=false,limitSeen=false,overturnSeen=false;
 let minFsSlide=Infinity,slideCombo="",anyHorizontal=false,minFsOver=Infinity,overCombo="";
 let torsionSeen=false,minN=Infinity;
 for(const c of sls){
  const base=toBase(combine(p,c),p,b,l,h,c,true);
  const s=solvePressure(base.n,base.mx,base.mz,b,l);
  const adj=p.pressureBasis==="NET"?overburden:0;
  combinationResults.push({id:c.id,level:"SLS",atBase:!!(c.atBase||c.precombined),
   fx:base.fx,fy:base.fy,fz:base.fz,mx:base.mx,my:base.my,mz:base.mz,
   weightsKn:base.weightsKn,n:base.n,ex:base.ex,ez:base.ez,hKn:base.hKn,
   slidingResistanceKn:base.n>0?p.frictionMu*base.n:0,
   fsSliding:base.hKn>EPS?(base.n>0?p.frictionMu*base.n/base.hKn:0):null,
   pressure:s});
  minN=Math.min(minN,base.n);
  if(Math.abs(base.my)>1e-6)torsionSeen=true;
  if(s.status==="UPLIFT")upliftSeen=true;
  if(s.status==="LIMIT")limitSeen=true;
  if(s.status==="OVERTURNING")overturnSeen=true;
  if(s.partial&&base.n>EPS)partialSeen=true;
  if(s.qmax!==null&&s.supported){
   if(s.qmax-adj>worstQmax){worstQmax=s.qmax-adj;worstQcombo=c.id;}
   worstQmin=Math.min(worstQmin,s.qmin-adj);}
  else if(!bearingBlocked)bearingBlocked=c.id+": "+s.reason;
  if(base.hKn>EPS){anyHorizontal=true;
   const fs=base.n>0?p.frictionMu*base.n/base.hKn:0;
   if(fs<minFsSlide){minFsSlide=fs;slideCombo=c.id;}}
  if(base.n>EPS){const eMag=Math.hypot(base.ex,base.ez);
   if(eMag>EPS){const ux=Math.abs(base.ex)/eMag,uz=Math.abs(base.ez)/eMag;
    const edge=Math.min(ux>EPS?(b/2)/ux:Infinity,uz>EPS?(l/2)/uz:Infinity);
    const fs=edge/eMag;
    if(fs<minFsOver){minFsOver=fs;overCombo=c.id;}}}}

 if(bearingBlocked)checks.push(chk("bearing","Soil bearing ("+p.pressureBasis+")",NOT_VERIFIED,
  worstQmax===-Infinity?null:worstQmax,p.qaKpa,"kPa",worstQcombo,
  "No bearing pass issued: "+bearingBlocked));
 else if(worstQmax===-Infinity)checks.push(chk("bearing","Soil bearing",NOT_VERIFIED,null,p.qaKpa,
  "kPa","","No SLS combination evaluated."));
 else checks.push(chk("bearing","Soil bearing ("+p.pressureBasis+")",
  worstQmax<=p.qaKpa?PASS:FAIL,worstQmax,p.qaKpa,"kPa",worstQcombo,
  (p.pressureBasis==="NET"?"Net pressure = gross − γ·Df ("+overburden.toFixed(1)+" kPa)."
   :"Gross pressure incl. weights per combination settings.")
  +(partialSeen?" Partial contact solved compression-only; see combination results.":"")));

 if(upliftSeen)checks.push(chk("uplift","Uplift / contact",FAIL,minN,0,"kN","",
  "Net uplift (N < 0) in an SLS combination — FAIL; no positive pressure from abs(N), no friction sliding pass without contact."));
 else if(limitSeen)checks.push(chk("uplift","Uplift / contact",FAIL,0,0,"kN","",
  "Limit equilibrium N≈0 in an SLS combination — explicitly not a pass."));
 else if(overturnSeen)checks.push(chk("uplift","Uplift / contact",FAIL,null,null,"","",
  "Resultant at/outside footing edge — overturning, no finite contact pressure."));
 else if(partialSeen&&!p.allowPartialContact)checks.push(chk("uplift","Uplift / contact",FAIL,0,0,"kPa","",
  "Partial contact (resultant outside kern / corner lift-off) and partial contact not allowed. qmax itself is solved compression-only."));
 else if(partialSeen)checks.push(chk("uplift","Uplift / contact",PASS,0,0,"kPa","",
  "Partial contact explicitly allowed; compression-only qmax used."));
 else if(!sls.length)checks.push(chk("uplift","Uplift / contact",NOT_VERIFIED,null,null,"","",
  "No SLS combination evaluated."));
 else checks.push(chk("uplift","Uplift / contact",PASS,worstQmin,0,"kPa","","Full contact, qmin ≥ 0."));

 if(!anyHorizontal)checks.push(chk("sliding","Sliding",NA,null,null,"","",
  "Zero horizontal demand in all evaluated SLS combinations."));
 else checks.push(chk("sliding","Sliding",minFsSlide>=p.requiredFsSliding?PASS:FAIL,
  minFsSlide,p.requiredFsSliding,"FS",slideCombo,
  "FS = R/H = μ·N/H, μ="+p.frictionMu+" (passive pressure / shear key ignored; N≤0 gives FS=0)."));
 if(minFsOver===Infinity)checks.push(chk("overturning","Overturning",NA,null,null,"","",
  "No eccentricity in evaluated SLS combinations."));
 else checks.push(chk("overturning","Overturning",minFsOver>=p.requiredFsOverturning?PASS:FAIL,
  minFsOver,p.requiredFsOverturning,"FS",overCombo,"FS = edge distance along the biaxial resultant eccentricity direction / |e|."));
 if(torsionSeen)checks.push(chk("torsion","Torsion My",NOT_VERIFIED,null,null,"","",
  "Non-zero My at base is recorded in combination results but torsional resistance is not verified by this engine."));

 /* ---- RC demand: envelope over ALL evaluated ULS combinations.
    Net pressure from factored external load (uniform footing self-weight
    cancels once); compression-only plane integrated exactly, including
    partial contact. ---- */
 const dX=p.effectiveDepthMm!=null?Number(p.effectiveDepthMm):hMm-p.coverMm-p.barDiaXMm/2;
 const dZ=p.effectiveDepthMm!=null?Number(p.effectiveDepthMm):hMm-p.coverMm-p.barDiaXMm-p.barDiaZMm/2;
 const dAvg=(dX+dZ)/2;
 const reinf=[];
 const ulsRows=[];
 for(const c of uls){
  const base=toBase(combine(p,c),p,b,l,h,c,false);
  const s=solvePressure(base.n,base.mx,base.mz,b,l);
  combinationResults.push({id:c.id,level:"ULS",atBase:!!(c.atBase||c.precombined),
   fx:base.fx,fy:base.fy,fz:base.fz,mx:base.mx,my:base.my,mz:base.mz,
   weightsKn:0,n:base.n,ex:base.ex,ez:base.ez,hKn:base.hKn,pressure:s});
  ulsRows.push({combo:c,base,s});}
 const rcRows=ulsRows.filter(r=>r.base.n>EPS&&r.s.supported&&r.s.plane);
 const ulsBad=ulsRows.filter(r=>!(r.base.n>EPS&&r.s.supported&&r.s.plane));
 if(ulsBad.length){
  const hard=ulsBad.some(r=>r.s.status==="UPLIFT"||r.s.status==="OVERTURNING");
  checks.push(chk("ulsEnvelope","ULS combination envelope",hard?FAIL:NOT_VERIFIED,null,null,"","",
   "ULS combination(s) not evaluable for RC design and NOT dropped from the envelope: "
   +ulsBad.map(r=>r.combo.id+" ["+r.s.status+", N="+r.base.n.toFixed(1)+" kN]").join("; ")
   +". Anchorage/top steel or a larger footing is required; concrete checks on the remaining combinations alone are not a PASS."));}
 if(!torsionSeen&&ulsRows.some(r=>Math.abs(r.base.my)>1e-6))
  checks.push(chk("torsion","Torsion My",NOT_VERIFIED,null,null,"","",
   "Non-zero My at base in a ULS combination; torsional resistance is not verified by this engine."));
 if(!rcRows.length){
  const why=!uls.length?"No ULS combination evaluated."
   :"No ULS combination with positive factored axial load and a supported pressure solution.";
  for(const[id,title]of[["shearX","One-way shear X"],["shearZ","One-way shear Z"],
   ["punching","Punching shear"],["flexureX","Flexure X"],["flexureZ","Flexure Z"]])
   checks.push(chk(id,title,NOT_VERIFIED,null,null,"","",why));
 }else{
  const pedB=p.pedestalBMm/1000,pedL=p.pedestalLMm/1000;
  const ox=p.pedestalOffsetXMm/1000,oz=p.pedestalOffsetZMm/1000;
  const clipRect=(poly,x0,x1,z0,z1)=>clipHalf(clipHalf(clipHalf(clipHalf(poly,
    x1,-1,0),-x0,1,0),z1,0,-1),-z0,0,1);
  /* Flexure first: ACI 318-19 Table 22.5.5.1(c) one-way shear strength
     depends on rho_w of the provided longitudinal steel. */
  const flexDesign={};
  for(const dirX of[true,false]){
   const dMm=dirX?dX:dZ,widthMm=dirX?lMm:bMm;
   let worst={mu:-1,combo:""};
   for(const{combo,s}of rcRows){
    const{a,bx,cz}=s.plane;let mu;
    if(dirX){const xf=ox+pedB/2,xf2=ox-pedB/2;
     mu=Math.max(integrateQ(clipRect(s.polygon,xf,b/2,-l/2,l/2),a,bx,cz,-xf,1,0),
                 integrateQ(clipRect(s.polygon,-b/2,xf2,-l/2,l/2),a,bx,cz,xf2,-1,0));}
    else{const zf=oz+pedL/2,zf2=oz-pedL/2;
     mu=Math.max(integrateQ(clipRect(s.polygon,-b/2,b/2,zf,l/2),a,bx,cz,-zf,0,1),
                 integrateQ(clipRect(s.polygon,-b/2,b/2,-l/2,zf2),a,bx,cz,zf2,0,-1));}
    if(mu>worst.mu)worst={mu,combo:combo.id};}
   const cantilever=((dirX?bMm-p.pedestalBMm:lMm-p.pedestalLMm)/2)
    -Math.abs(dirX?p.pedestalOffsetXMm:p.pedestalOffsetZMm);
   /* One-way shear demand (section at d from face) and the longitudinal
      steel rho_w needs so phiVc >= Vu under Table 22.5.5.1(c). If the
      required coefficient exceeds the 0.42 cap, steel cannot fix it:
      leave shear to FAIL explicitly (thickness/plan must change). */
   const dM=dMm/1000;let worstVu={vu:-1,combo:""};
   for(const{combo,s}of rcRows){
    const{a,bx,cz}=s.plane;let vu;
    if(dirX){const x1=ox+pedB/2+dM,x2=ox-pedB/2-dM;
     vu=Math.max(x1<b/2?integrateQ(clipRect(s.polygon,x1,b/2,-l/2,l/2),a,bx,cz,1,0,0):0,
                 x2>-b/2?integrateQ(clipRect(s.polygon,-b/2,x2,-l/2,l/2),a,bx,cz,1,0,0):0);}
    else{const z1=oz+pedL/2+dM,z2=oz-pedL/2-dM;
     vu=Math.max(z1<l/2?integrateQ(clipRect(s.polygon,-b/2,b/2,z1,l/2),a,bx,cz,1,0,0):0,
                 z2>-l/2?integrateQ(clipRect(s.polygon,-b/2,b/2,-l/2,z2),a,bx,cz,1,0,0):0);}
    if(vu>worstVu.vu)worstVu={vu,combo:combo.id};}
   const coeffNeed=worstVu.vu*1000/(0.75*p.lambdaConcrete*Math.sqrt(p.fcMpa)*widthMm*dMm);
   const rhoNeed=coeffNeed<=0.42?Math.pow(coeffNeed/0.66,3):0;
   const asShear=(rhoNeed>0&&rhoNeed<=0.02)?rhoNeed*widthMm*dMm:0;
   flexDesign[dirX?"X":"Z"]={worst,worstVu,
    r:designFlexure(p,worst.mu,widthMm,dMm,hMm,cantilever,dirX?"X":"Z",asShear)};}
  for(const dirX of[true,false]){
   const dMm=dirX?dX:dZ,dM=dMm/1000,widthMm=dirX?lMm:bMm;
   const fd=flexDesign[dirX?"X":"Z"].r;
   const rhoW=(fd.asProvidedMm2>0?fd.asProvidedMm2:fd.asRequiredMm2)/(widthMm*dMm);
   /* ACI 318-19 Table 22.5.5.1(c), no shear reinforcement, lambda_s=1
      for shallow foundations (13.2.6.2): vc=min(0.66*rho_w^(1/3),0.42)
      *lambda*sqrt(f'c) MPa. The old 0.17 coefficient is ACI 318-14. */
   const phiVc=0.75*Math.min(0.66*Math.cbrt(rhoW),0.42)
    *p.lambdaConcrete*Math.sqrt(p.fcMpa)*widthMm*dMm/1000;
   const worst=flexDesign[dirX?"X":"Z"].worstVu;
   checks.push(chk(dirX?"shearX":"shearZ","One-way shear "+(dirX?"X":"Z"),
    worst.vu<=phiVc?PASS:FAIL,worst.vu,phiVc,"kN",worst.combo,
    "ACI 318-19 Table 22.5.5.1(c), φVc=0.75·min(0.66ρw^⅓,0.42)λ√f'c·b·d"
    +" (ρw="+rhoW.toFixed(4)+", λs=1 per §13.2.6.2), section at d="+dMm.toFixed(0)
    +" mm from face; demand enveloped over ULS combinations, compression-only pressure."));}

  const b1=p.pedestalBMm+dAvg,b2=p.pedestalLMm+dAvg,bo=2*(b1+b2);
  const beta=Math.max(p.pedestalBMm,p.pedestalLMm)/Math.min(p.pedestalBMm,p.pedestalLMm);
  const vc=Math.min(0.33,Math.min(0.17*(1+2/beta),0.083*(40*dAvg/bo+2)))
           *p.lambdaConcrete*Math.sqrt(p.fcMpa);
  const phiVcStress=0.75*vc;
  const critOutside=Math.abs(ox)+b1/2000>b/2+1e-9||Math.abs(oz)+b2/2000>l/2+1e-9;
  let worstP={v:-1,combo:"",vu:0};
  for(const{combo,base,s}of rcRows){
   const{a,bx,cz}=s.plane;
   const crit=clipRect(s.polygon,ox-b1/2000,ox+b1/2000,oz-b2/2000,oz+b2/2000);
   const inside=integrateQ(crit,a,bx,cz,1,0,0);
   /* Inside reaction moment subtracted too (r3 #6). */
   const mzInside=integrateQ(crit,a,bx,cz,0,1,0);
   const mxInside=-integrateQ(crit,a,bx,cz,0,0,1);
   const vuP=Math.max(0,base.n-inside);
   const gamVz=1-1/(1+(2/3)*Math.sqrt(b1/b2));
   const Jz=dAvg*Math.pow(b1,3)/6+b2*Math.pow(dAvg,3)/6+dAvg*b2*Math.pow(b1/2,2)*2;
   const gamVx=1-1/(1+(2/3)*Math.sqrt(b2/b1));
   const Jx=dAvg*Math.pow(b2,3)/6+b1*Math.pow(dAvg,3)/6+dAvg*b1*Math.pow(b2/2,2)*2;
   const mzPed=(base.mz-mzInside)-ox*(base.n-inside),mxPed=(base.mx-mxInside)+oz*(base.n-inside);
   const v=vuP*1000/(bo*dAvg)
     +gamVz*Math.abs(mzPed)*1e6*(b1/2)/Jz
     +gamVx*Math.abs(mxPed)*1e6*(b2/2)/Jx;
   if(v>worstP.v)worstP={v,combo:combo.id,vu:vuP};}
  checks.push(chk("punching","Punching shear (incl. unbalanced moment)",
   critOutside?NOT_VERIFIED:(worstP.v<=phiVcStress?PASS:FAIL),
   worstP.v,phiVcStress,"MPa",worstP.combo,
   "ACI 318-19 §22.6; bo="+bo.toFixed(0)+" mm, d="+dAvg.toFixed(0)
   +" mm, Vu="+worstP.vu.toFixed(1)+" kN, αs=40 interior assumed, λs=1 per §13.2.6.2"
   +(critOutside?"; critical section reaches footing edge — interior assumption NOT VERIFIED.":".")));

  for(const dirX of[true,false]){
   const dMm=dirX?dX:dZ;
   const{worst,r}=flexDesign[dirX?"X":"Z"];
   reinf.push(r);
   checks.push(chk(dirX?"flexureX":"flexureZ","Flexure "+(dirX?"X":"Z")+" (bottom)",
    r.status,worst.mu,(r.phiMnKnM!=null?r.phiMnKnM:null),"kN·m",worst.combo,
    "Mu enveloped over ULS combinations at pedestal face, d="+dMm.toFixed(0)
    +" mm. As,req="+r.asRequiredMm2.toFixed(0)+" mm², provided "+r.barCount+"Ø"
    +r.barDiaMm.toFixed(0)+" ("+r.asProvidedMm2.toFixed(0)+" mm²) @ "
    +r.spacingMm.toFixed(0)+" mm. "+r.note));
   checks.push(chk(dirX?"anchorageX":"anchorageZ","Development/anchorage "+(dirX?"X":"Z"),
    r.developmentLengthMm<=r.availableLengthMm?PASS:FAIL,
    r.developmentLengthMm,r.availableLengthMm,"mm",worst.combo,
    "ACI 318-19 §25.4.2 simplified ld (ψt=ψe=1, ψs by db, cb=min(cover+db/2, spacing/2) per §25.4.2.3, Ktr=0, (cb)/db capped 2.5, ld ≥ 300 mm); available = cantilever − cover."));}

  const govPu=Math.max(...rcRows.map(r=>r.base.n));
  const minUls=ulsRows.length?Math.min(...ulsRows.map(r=>r.base.n)):govPu;
  /* maxEcc is normalised by B/12, so the kern limit (resultant at B/6,
     qmin=0, partial contact / hogging begins) is maxEcc=2 — NOT 1.
     The old >1 threshold demanded B>12*ex (e.g. 6.5 m for ex=542 mm),
     making a full PASS practically impossible; corrected 2026-12-12. */
  const maxEcc=Math.max(...rcRows.map(r=>Math.max(Math.abs(r.base.ex)/(b/12),Math.abs(r.base.ez)/(l/12))));
  const topNeeded=minUls<govPu*0.5&&maxEcc>2;
  checks.push(chk("topSteel","Top reinforcement",topNeeded?NOT_VERIFIED:NA,null,null,"","",
   topNeeded?"Hogging/uplift-type demand indicated; top mat design not verified by this engine version."
    :"No hogging demand indicated under governing combinations; minimum bottom steel governs."));
  if(backfillWeight(p,b,l,h)>EPS&&p.includeBackfill!==false)
   notes.push("ULS net pressure excludes uniform footing self-weight (cancels once); factored backfill pressure on the footing is not separately verified.");
 }

 /* Checks this engine does not perform. They stay NOT_VERIFIED — and
    therefore block an Overall PASS — until the engineer attests an
    external verification WITH a reference (mirrors the Python agent). */
 for(const[cid,title,prefix,why]of[
  ["settlement","Settlement","settlement",
   "no soil profile/compressibility data or settlement limit supplied to this engine; a bearing-pressure PASS does not verify settlement"],
  ["groundwater","Groundwater","groundwater",
   "no groundwater/table depth supplied; buoyancy/uplift and effective-stress effects are not verified"]]){
  const attested=p[prefix+"VerifiedByEngineer"]===true;
  const ref=String(p[prefix+"VerificationRef"]||"").trim();
  if(attested&&ref)checks.push(chk(cid,title,PASS,null,null,"","",
   "Not computed by this engine; engineer attests external verification — reference: "+ref+"."));
  else if(attested)checks.push(chk(cid,title,NOT_VERIFIED,null,null,"","",
   "Not performed by this engine, and the engineer attestation ("+prefix
   +"VerifiedByEngineer) has no reference — set "+prefix
   +"VerificationRef citing the external check."));
  else checks.push(chk(cid,title,NOT_VERIFIED,null,null,"","",
   "Not performed: "+why+". Supply the data, or set "+prefix
   +"VerifiedByEngineer=true with "+prefix
   +"VerificationRef citing the external check."));}
 const verdictOf=subset=>subset.some(c=>c.status===FAIL)?FAIL
  :subset.some(c=>c.status===NOT_VERIFIED)?NOT_VERIFIED:PASS;
 const computedOverall=verdictOf(checks.filter(c=>c.id!=="settlement"&&c.id!=="groundwater"));
 const notPerformed=checks.filter(c=>(c.id==="settlement"||c.id==="groundwater")
  &&c.status===NOT_VERIFIED).map(c=>c.title);
 const overall=verdictOf(checks);
 notes.push("Overall PASS requires every check, including settlement and groundwater; a computed-checks PASS alone is not a complete verification.");
 notes.push("Axes: X/Z in plan, Y down, Fy positive compression; q=N/A+Mz·x/Iz−Mx·z/Ix; Mbase=M+r×F.");
 notes.push("Code basis: "+p.codeBasis+". SBC edition/compliance NOT claimed — confirm with responsible engineer.");
 notes.push("Reference-file comparison (Excel/Robot) NOT VERIFIED unless source files are supplied and aligned.");
 return{overall,computedOverall,computedChecksOverall:computedOverall,notPerformed,
  mode:p.mode,bMm,lMm,hMm,auto:null,inputSize:{bMm:p.bMm,lMm:p.lMm,hMm:p.hMm},
  preliminary:overall!==PASS,checks,reinforcement:reinf,combinationResults,
  trials:trials||[],combinationsUsed:combos,notes};
}

/* Minimum plan area for bearing alone (centric lower bound): solves
   qaEff*A = P_ext + weights(A) exactly for the engine's weight model.
   Eccentricity/moments can only increase the area actually needed, so
   this is a floor, labelled as such wherever it is shown. */
function requiredBearingAreaM2(p,combos,missing,hMm){
 const h=hMm/1000,depth=Math.max(0,p.foundingDepthMm/1000-h);
 const qaEff=p.qaKpa+(p.pressureBasis==="NET"?p.gammaSoilKnM3*(p.foundingDepthMm/1000):0);
 const perArea=(p.includeSelfWeight!==false?h*p.gammaConcreteKnM3:0)
              +(p.includeBackfill!==false?depth*p.gammaSoilKnM3:0);
 const pedArea=(p.pedestalBMm/1000)*(p.pedestalLMm/1000);
 let best={areaM2:0,combination:"",qaEffKpa:qaEff,weightsPerAreaKpa:perArea};
 for(const c of combos){
  if(c.level!=="SLS"||comboMissing(p,c,missing).length)continue;
  const ext=combine(p,c).fy;
  let a;
  if(c.includeWeights===false)a=qaEff>0?ext/qaEff:Infinity;
  else{
   const f=c.factors||{},dead=("DL" in f)?f.DL:f.CL;
   const df=isNum(dead)?Number(parseNumber(dead)):1;
   const denom=qaEff-df*perArea;
   const numer=ext+df*(Number(p.centralWeightKn||0)
    -(p.includeBackfill!==false?pedArea*depth*p.gammaSoilKnM3:0));
   a=denom>EPS?numer/denom:(numer>0?Infinity:0);}
  if(a>best.areaM2)best={areaM2:a,combination:c.id,qaEffKpa:qaEff,weightsPerAreaKpa:perArea};}
 return best;}

/* Bearing-only screen (SLS combinations, exact same qmax/status as the
   bearing check in evaluate). AUTO uses it to skip the full RC envelope
   for candidates that cannot pass bearing — the dominant cost when
   typing, since most trial sizes fail bearing. */
function quickBearing(p,combos,missing,bMm,lMm,hMm){
 const b=bMm/1000,l=lMm/1000,h=hMm/1000;
 const overburden=p.gammaSoilKnM3*(p.foundingDepthMm/1000);
 const adj=p.pressureBasis==="NET"?overburden:0;
 let worst=-Infinity,worstCombo="",blocked=null,any=false;
 for(const c of combos){
  if(c.level!=="SLS"||comboMissing(p,c,missing).length)continue;
  any=true;
  const base=toBase(combine(p,c),p,b,l,h,c,true);
  const pr=solvePressure(base.n,base.mx,base.mz,b,l);
  if(pr.qmax!==null&&pr.supported){
   if(pr.qmax-adj>worst){worst=pr.qmax-adj;worstCombo=c.id;}}
  else if(!blocked)blocked=c.id+": "+pr.reason;}
 if(blocked)return{status:NOT_VERIFIED,qmax:worst===-Infinity?null:worst,
  combination:worstCombo,reason:"No bearing pass issued: "+blocked};
 if(!any)return{status:NOT_VERIFIED,qmax:null,combination:"",
  reason:"No SLS combination evaluated."};
 return{status:worst<=p.qaKpa?PASS:FAIL,qmax:worst,combination:worstCombo,
  reason:"qmax="+worst.toFixed(3)+" kPa vs qa="+p.qaKpa+" kPa ("+worstCombo+")"};}

function autoSize(p,combos,missing,gapsCore){
 const trials=[];
 const step=Number(p.autoStepMm)>0?Number(p.autoStepMm):100;
 const bearingOnly=p.autoCriterion==="BEARING_ONLY";
 const userSetMax=p.autoMaxMm!==null&&p.autoMaxMm!==undefined
  &&Number(p.autoMaxMm)>0&&Number(p.autoMaxMm)!==AUTO_DEFAULT_MAX_MM;
 const maxMm=userSetMax?Number(p.autoMaxMm):AUTO_DEFAULT_MAX_MM;
 let candidates=[];
 /* Bounded by index arithmetic BEFORE looping (r3 #5). */
 const dimsFrom=lo=>{if(!isFinite(lo)||!isFinite(maxMm)||maxMm<lo)return null;
  const span=(maxMm-lo)/step;
  if(!isFinite(span)||span>400)return null;
  const n=Math.floor(span+1e-9)+1,d=[];
  for(let i=0;i<n;i++)d.push(lo+i*step);
  if(d[d.length-1]<maxMm-1e-9)d.push(maxMm);return d;};
 if(p.autoSquareOnly){
  const lo=p.autoMinMm!=null?Number(p.autoMinMm):Math.ceil((Math.max(p.pedestalBMm,p.pedestalLMm)+300)/step)*step;
  const dims=dimsFrom(lo);
  candidates=dims?dims.map(v=>[v,v]):null;
 }else{
  const minB=p.autoMinMm!=null?Number(p.autoMinMm):Math.ceil((p.pedestalBMm+300)/50)*50;
  const minL=p.autoMinMm!=null?Number(p.autoMinMm):Math.ceil((p.pedestalLMm+300)/50)*50;
  /* Wide ratio range: uniaxial moment legitimately wants an elongated
     footing; a tight ratio band around the entered size forced +54%
     area just to clear the kern (Omar case qa150). Smallest area wins. */
  const dimsB=dimsFrom(minB),dimsL=dimsFrom(minL);
  if(!dimsB||!dimsL||dimsB.length*dimsL.length>20000)candidates=null;
  else for(const bb of dimsB)for(const ll of dimsL)
   if(bb/ll>=0.45&&bb/ll<=2.2)candidates.push([bb,ll]);
  /* Sort by area with a mild shape penalty vs the entered ratio, so a
     centric load stays near-square while a uniaxial moment may still
     elongate when that is genuinely the smallest concrete volume. */
  const ratio0=p.bMm/p.lMm,eff=c=>c[0]*c[1]*(1+0.18*Math.abs(Math.log((c[0]/c[1])/ratio0)));
  if(candidates)candidates.sort((x,y)=>(eff(x)-eff(y))||(x[0]*x[1]-y[0]*y[1]));}
 if(!candidates){
  const r=evaluate(p,p.bMm,p.lMm,p.hMm,combos,null,missing,gapsCore);
  r.checks.unshift(chk("autoSearch","AUTO search bounds",NOT_VERIFIED,null,null,"","",
   "AUTO candidate count is unbounded for the given autoMinMm/autoMaxMm/autoStepMm; search refused instead of hanging. Increase autoStepMm or narrow the range."));
  r.overall=r.checks.some(c=>c.status===FAIL)?FAIL:NOT_VERIFIED;
  r.computedOverall=r.overall;r.preliminary=true;r.trials=trials;return r;}
 const h0=Number(p.hMm),hMax=Math.min(2000,h0+500);
 const req=requiredBearingAreaM2(p,combos,missing,h0);
 let accepted=null,firstRcOnly=null,firstNoFail=null,largest=null,anyBearingPass=false;
 const UNFIXABLE=/^(coverage|inputCompleteness|combos|torsion|input|settlement|groundwater)$/;
 if(!candidates.length){
  largest=evaluate(p,maxMm,maxMm,h0,combos,null,missing,gapsCore);
 }else{
  let h=h0;
  while(true){
   anyBearingPass=false;
   for(const[cb,cl]of candidates){
    const qb=quickBearing(p,combos,missing,cb,cl,h);
    if(qb.status!==PASS){
     /* Cannot be accepted: record the rejected trial without paying
        for the full RC envelope. The largest candidate is fully
        evaluated after the scan if nothing is accepted. */
     if(trials.length<200)trials.push({bMm:cb,lMm:cl,hMm:h,
      qMaxKpa:qb.qmax,
      footingWeightKn:footingWeight(p,cb/1000,cl/1000,h/1000),
      backfillWeightKn:backfillWeight(p,cb/1000,cl/1000,h/1000),
      governing:"Soil bearing",accepted:false,
      rejectionReason:"bearing "+qb.status+": "+qb.reason});
     continue;}
    anyBearingPass=true;
    const r=evaluate(p,cb,cl,h,combos,null,missing,gapsCore);
    if(h===h0&&cb===candidates[candidates.length-1][0]
       &&cl===candidates[candidates.length-1][1])largest=r;
    const bearing=r.checks.find(c=>c.id==="bearing")||null;
    const hardFail=r.checks.filter(c=>c.status===FAIL);
    /* ALL_CHECKS acceptance requires a computed-checks PASS: a size
       merely NOT_VERIFIED on a computed check (e.g. top steel) is NOT
       accepted — the search keeps enlarging, smallest area first.
       Settlement/groundwater are not size-fixable and never trigger
       enlargement; they keep Overall NOT_VERIFIED separately. */
    const nvChecks=r.checks.filter(c=>c.status===NOT_VERIFIED
     &&c.id!=="settlement"&&c.id!=="groundwater");
    const isAccepted=bearingOnly?(bearing&&bearing.status===PASS)
     :(r.computedOverall===PASS&&bearing&&bearing.status===PASS);
    if(!bearingOnly&&!firstNoFail&&!hardFail.length&&bearing&&bearing.status===PASS)firstNoFail=r;
    const reject=bearingOnly
     ?("bearing "+(bearing?bearing.status:"?")+": qmax="
       +(bearing&&bearing.demand!=null?bearing.demand.toFixed(3):"—")
       +" kPa vs qa="+p.qaKpa+" kPa"+(bearing&&bearing.reason?" — "+bearing.reason:""))
     :(hardFail.concat(nvChecks).map(c=>c.title+" "+c.status+": "+c.reason).join("; ")||"bearing not verified/pass");
    if(trials.length<200||isAccepted)trials.push({bMm:cb,lMm:cl,hMm:h,
     qMaxKpa:bearing?bearing.demand:null,
     footingWeightKn:footingWeight(p,cb/1000,cl/1000,h/1000),
     backfillWeightKn:backfillWeight(p,cb/1000,cl/1000,h/1000),
     governing:hardFail.length?hardFail[0].title:(bearing?bearing.title:""),
     accepted:!!isAccepted,rejectionReason:isAccepted?"":reject});
    if(isAccepted){accepted=r;break;}
    if(!bearingOnly&&bearing&&bearing.status===PASS&&hardFail.length
       &&hardFail.every(c=>/^(shear|punching|flexure|anchorage)/.test(c.id))
       &&!firstRcOnly)firstRcOnly=r;
   }
   if(accepted||bearingOnly)break;
   /* Bearing fails even at the largest size within the cap: a thicker
      footing only adds weight, so stop and FAIL explicitly at the cap
      instead of silently enlarging plan or thickness to force a pass. */
   if(!anyBearingPass)break;
   /* No computed-checks PASS at this thickness. Thicken (bounded h0..h0+500) only
      when every blocking check is size/thickness-fixable; missing
      input / coverage / torsion can never be fixed by enlarging. */
   const probe=firstNoFail||firstRcOnly;
   const blocking=probe?probe.checks.filter(c=>(c.status===FAIL||c.status===NOT_VERIFIED)&&c.id!=="settlement"&&c.id!=="groundwater"):[];
   /* Thickening cannot fix a NOT_VERIFIED-only top-steel block (ULS
      eccentricity is thickness-independent); only RC FAILs justify it. */
   if(h<hMax&&blocking.some(c=>c.status===FAIL)&&blocking.every(c=>!UNFIXABLE.test(c.id))){h+=50;continue;}
   break;
  }
 }
 if(!accepted&&!firstRcOnly&&!largest&&candidates.length){
  const last=candidates[candidates.length-1];
  largest=evaluate(p,last[0],last[1],h0,combos,null,missing,gapsCore);}
 const r=accepted||firstNoFail||firstRcOnly||largest
  ||evaluate(p,p.bMm,p.lMm,p.hMm,combos,null,missing,gapsCore);
 const capReached=!accepted;
 const maxAreaM2=candidates.length
  ?Math.max(...candidates.map(c=>c[0]*c[1]))/1e6:(maxMm*maxMm)/1e6;
 /* Correction record: smallest no-FAIL size -> smallest size whose
    computed checks PASS (Overall may stay NOT_VERIFIED for
    settlement/groundwater, which enlargement cannot close). */
 const corrFrom=firstNoFail&&accepted&&
   (firstNoFail.bMm!==accepted.bMm||firstNoFail.lMm!==accepted.lMm||firstNoFail.hMm!==accepted.hMm)
   ?firstNoFail:null;
 r.correction=corrFrom?{applied:true,mode:"AUTO",
   from:{bMm:corrFrom.bMm,lMm:corrFrom.lMm,hMm:corrFrom.hMm,overall:corrFrom.overall,computedOverall:corrFrom.computedOverall},
   to:{bMm:accepted.bMm,lMm:accepted.lMm,hMm:accepted.hMm,overall:accepted.overall,computedOverall:accepted.computedOverall},
   blocking:corrFrom.checks.filter(c=>(c.status===FAIL||c.status===NOT_VERIFIED)&&c.id!=="settlement"&&c.id!=="groundwater")
     .map(c=>({id:c.id,title:c.title,status:c.status})),
   areaIncreasePct:100*(accepted.bMm*accepted.lMm/(corrFrom.bMm*corrFrom.lMm)-1)}
  :(!accepted&&!bearingOnly&&firstNoFail?{applied:false,mode:"AUTO",
   from:{bMm:firstNoFail.bMm,lMm:firstNoFail.lMm,hMm:firstNoFail.hMm,overall:firstNoFail.overall,computedOverall:firstNoFail.computedOverall},
   to:null,blocking:firstNoFail.checks.filter(c=>(c.status===FAIL||c.status===NOT_VERIFIED)&&c.id!=="settlement"&&c.id!=="groundwater")
     .map(c=>({id:c.id,title:c.title,status:c.status})),
   reason:"No computed-checks PASS size within the AUTO cap of "+maxMm+" mm / thickness "+h0+"–"+hMax+" mm."}:null);
 r.auto={maxMm,maxSource:userSetMax?"user":"default",stepMm:step,correction:r.correction,
  criterion:p.autoCriterion,capReached,
  requiredAreaM2:isFinite(req.areaM2)?req.areaM2:null,
  requiredAreaCombination:req.combination,
  requiredSquareSideMm:isFinite(req.areaM2)&&req.areaM2>0?1000*Math.sqrt(req.areaM2):null,
  maxAreaWithinCapM2:maxAreaM2,thicknessSearchMaxMm:hMax};
 r.trials=trials;
 if(capReached&&trials.length
    &&!trials.some(x=>x.bMm===r.bMm&&x.lMm===r.lMm&&x.hMm===r.hMm)){
  const bearing=r.checks.find(c=>c.id==="bearing")||null;
  trials.push({bMm:r.bMm,lMm:r.lMm,hMm:r.hMm,qMaxKpa:bearing?bearing.demand:null,
   footingWeightKn:footingWeight(p,r.bMm/1000,r.lMm/1000,r.hMm/1000),
   backfillWeightKn:backfillWeight(p,r.bMm/1000,r.lMm/1000,r.hMm/1000),
   governing:"AUTO cap "+maxMm+" mm",accepted:false,
   rejectionReason:"Largest size within the AUTO cap ("+maxMm+" mm) — still not accepted."});}
 const reqTxt=isFinite(req.areaM2)
  ?"Required bearing area (centric lower bound, weights included) = "
   +req.areaM2.toFixed(2)+" m²"+(req.combination?" ("+req.combination+")":"")
   +(req.areaM2>0?", equivalent square side ≈ "+(1000*Math.sqrt(req.areaM2)).toFixed(0)+" mm":"")
   +"; eccentricity/moments may require more."
  :"Required bearing area is unbounded: footing/backfill weight per m² ("
   +req.weightsPerAreaKpa.toFixed(1)+" kPa) already reaches qa — no plan size can pass bearing.";
 if(capReached&&r.checks.some(c=>c.status===FAIL)){
  const bearing=r.checks.find(c=>c.id==="bearing")||null;
  r.checks.push(chk("autoLimit","AUTO size limit",FAIL,
   isFinite(req.areaM2)?req.areaM2:null,maxAreaM2,"m²","",
   "No size within the AUTO cap of "+maxMm+" mm ("
   +(userSetMax?"user-set autoMaxMm":"default cap; set autoMaxMm explicitly to change it")
   +") is accepted — FAIL, not enlarged silently beyond the cap. "
   +reqTxt+" Largest area within cap = "+maxAreaM2.toFixed(2)+" m² at "
   +r.bMm+"×"+r.lMm+"×"+r.hMm+" mm"
   +(bearing&&bearing.demand!=null?", qmax="+bearing.demand.toFixed(2)
     +" kPa vs qa="+p.qaKpa+" kPa":"")
   +". Reduce the load, improve the soil (higher qa), or explicitly raise autoMaxMm."));
  r.overall=FAIL;r.preliminary=true;}
 r.notes=r.notes.concat([
  "AUTO max plan size = "+maxMm+" mm ("
  +(userSetMax?"user-set autoMaxMm":"default cap — set autoMaxMm to change it")
  +"); step "+step+" mm; thickness search "+h0+"–"+hMax+" mm. "+reqTxt,
  bearingOnly
   ?"AUTO (BEARING_ONLY): accepted size passes bearing only — overall status still reflects every other check, NOT VERIFIED items are not a general pass. Rejected trials list qmax vs qa."
   :"AUTO: smallest-area size whose computed checks PASS is accepted; a merely NOT_VERIFIED computed check (e.g. top steel) triggers the minimum enlargement (see correction record). Settlement/groundwater never trigger enlargement and keep Overall NOT VERIFIED until attested with a reference.",
  capReached?"AUTO: cap reached — no candidate within "+maxMm
   +" mm was accepted; the size shown is within the cap with its failing checks — not a pass, and not enlarged beyond the cap.":""]
  .filter(Boolean));
 return r;}

/* MANUAL suggestion only (Omar 2026-12-12): entered dimensions are
   FIXED — Calculate never changes them and the MANUAL result is shown
   exactly as entered. This helper only searches, from the entered
   size upward in 50 mm steps (smallest area first, then thickness
   +50 mm to h+500), for the first size whose COMPUTED checks PASS,
   and returns it as a separate suggestion (applied:false always).
   Settlement/groundwater are not size-fixable and never block or
   trigger the suggestion. Plain design() MANUAL is unchanged. */
function correctDimensions(raw){
 if(!raw||typeof raw!=="object"||Array.isArray(raw))raw={};
 const[p,gaps]=normalize(raw);
 const combos=(p.combinations&&p.combinations.length)?p.combinations:defaultCombinations();
 const missing=missingComponents(raw);
 const gapsCore=CORE_KEYS.filter(k=>!(k in raw));
 const errors=validate(p);
 const from={bMm:p.bMm,lMm:p.lMm,hMm:p.hMm};
 if(errors.length)return{applied:false,suggestion:null,from,to:null,result:null,
   blocking:[{id:"input",title:"Input validation",status:NOT_VERIFIED}],reason:errors.join("; ")};
 const cur=evaluate(p,p.bMm,p.lMm,p.hMm,combos,null,missing,gapsCore);
 from.overall=cur.overall;from.computedOverall=cur.computedOverall;
 const blocking=cur.checks.filter(c=>(c.status===FAIL||c.status===NOT_VERIFIED)
   &&c.id!=="settlement"&&c.id!=="groundwater")
   .map(c=>({id:c.id,title:c.title,status:c.status}));
 if(cur.computedOverall===PASS)return{applied:false,alreadyComputedPass:true,
   suggestion:null,from,to:null,result:cur,blocking:[]};
 const UNFIXABLE=/^(coverage|inputCompleteness|combos|torsion|input)$/;
 if(blocking.some(c=>UNFIXABLE.test(c.id)))
   return{applied:false,suggestion:null,from,to:null,result:cur,blocking,
     reason:"Blocking check(s) cannot be fixed by enlarging: "+blocking.filter(c=>UNFIXABLE.test(c.id)).map(c=>c.title).join(", ")};
 const cap=Math.max(Number(p.autoMaxMm)>0?Number(p.autoMaxMm):AUTO_DEFAULT_MAX_MM,p.bMm,p.lMm);
 const step=50,cands=[];
 const nb=Math.floor((cap-p.bMm)/step)+1,nl=Math.floor((cap-p.lMm)/step)+1;
 if(!(nb>0&&nl>0&&nb<=400&&nl<=400&&nb*nl<=20000))
  return{applied:false,suggestion:null,from,to:null,result:cur,blocking,
   reason:"Suggestion search bounds are too large; refused instead of hanging."};
 for(let i=0;i<nb;i++)for(let j=0;j<nl;j++)cands.push([p.bMm+i*step,p.lMm+j*step]);
 cands.sort((x,y)=>(x[0]*x[1]-y[0]*y[1])||((x[0]-p.bMm)+(x[1]-p.lMm))-((y[0]-p.bMm)+(y[1]-p.lMm)));
 const hMax=Math.min(2000,p.hMm+500);
 for(let h=p.hMm;h<=hMax+1e-9;h+=step){
  for(const[cb,cl]of cands){
   if(cb===p.bMm&&cl===p.lMm&&h===p.hMm)continue;
   if(quickBearing(p,combos,missing,cb,cl,h).status!==PASS)continue;
   const r=evaluate(p,cb,cl,h,combos,null,missing,gapsCore);
   if(r.computedOverall===PASS){
    const suggestion={bMm:cb,lMm:cl,hMm:h,overall:r.overall,
      computedOverall:PASS,notPerformed:r.notPerformed,
      areaIncreasePct:100*(cb*cl/(p.bMm*p.lMm)-1)};
    return{applied:false,suggestion,suggestedResult:r,from,to:null,
      result:cur,blocking,areaIncreasePct:suggestion.areaIncreasePct};}}}
 return{applied:false,suggestion:null,from,to:null,result:cur,blocking,
   reason:"No computed-checks PASS size within "+cap+" mm plan / thickness to "+hMax+" mm."};}

function design(raw){
 if(!raw||typeof raw!=="object"||Array.isArray(raw))raw={_invalid:raw};
 const[p,gaps]=normalize(raw);
 const combos=(p.combinations&&p.combinations.length)?p.combinations:defaultCombinations();
 const missing=missingComponents(raw);
 const gapsCore=CORE_KEYS.filter(k=>!(k in raw));
 const errors=validate(p);
 if(errors.length)return[{overall:NOT_VERIFIED,computedOverall:NOT_VERIFIED,
  computedChecksOverall:NOT_VERIFIED,notPerformed:["Settlement","Groundwater"],
  mode:p.mode,bMm:p.bMm,lMm:p.lMm,hMm:p.hMm,
  inputSize:{bMm:p.bMm,lMm:p.lMm,hMm:p.hMm},preliminary:true,
  checks:[chk("input","Input validation",NOT_VERIFIED,null,null,"","",errors.join("; "))],
  reinforcement:[],combinationResults:[],trials:[],combinationsUsed:combos,
  notes:["Invalid input — no design performed."]},gaps];
 return[p.mode==="AUTO"?autoSize(p,combos,missing,gapsCore)
  :evaluate(p,p.bMm,p.lMm,p.hMm,combos,null,missing,gapsCore),gaps];}

const api={LOAD_CASES,DEFAULTS,defaultCombinations,design,evaluate,validate,
 solvePressure,soilPressure,flexureCapacity,toBase,missingComponents,
 normalizeDigits,parseNumber,requiredBearingAreaM2,quickBearing,correctDimensions,suggestDimensions:correctDimensions,AUTO_DEFAULT_MAX_MM};
if(typeof module!=="undefined"&&module.exports)module.exports=api;
root.FootingEngine=api;
})(typeof window!=="undefined"?window:globalThis);
