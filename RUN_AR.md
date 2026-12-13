# تشغيل Industrial Review Agent — تعليمات قصيرة

المتطلبات: Python 3.10+ فقط، بدون أي مكتبات خارجية. على ويندوز استبدل
`python3` بـ `py` في الأوامر التالية.

## 1) الحالة الأصلية (loads.csv + spec.txt + geotech.pdf)

```bash
python3 -m industrial_review_agent examples/project-sample/loads.csv \
    examples/project-sample/spec.txt examples/project-sample/geotech.pdf
```

النتيجة المتوقعة: **Overall: NOT_VERIFIED (2 checks not performed)** ·
computed: 10 PASS / 3 NA · 2250×2650×500 mm · 0 conflicts · 0 gaps.
أي: الفحوص المحسوبة PASS لكن Settlement/Groundwater غير منفذين.
كود الخروج 1 متوقَّع هنا (ليس خطأ تشغيل): الفحوص المحسوبة ناجحة، لكن
الهبوط والمياه الجوفية غير منفذة لعدم توفر بياناتهما، فلا يصدر PASS كلي.
طول التطوير Ø16 في التقرير = 356.92 mm (ψs=0.8).

ملخص سطر واحد، ومخرجات JSON:

```bash
python3 -m industrial_review_agent examples/project-sample/loads.csv \
    examples/project-sample/spec.txt examples/project-sample/geotech.pdf --summary
python3 -m industrial_review_agent examples/project-sample/loads.csv \
    examples/project-sample/spec.txt examples/project-sample/geotech.pdf --json
```

في JSON: `overall` و`computedChecksOverall` و`notPerformed` منفصلة.

## 2) الاختبارات

```bash
python3 -m unittest discover -s tests -v    # 107 اختبارات (يلزم Node للمجموعة الكاملة: فاحص الويب + مطابقة Python/JS)
python3 -m industrial_review_agent --demo
```

## 3) الحالات الحدّية لفاحص المدخلات

افتح `web/index.html` في المتصفح والصق كل حالة من
`edge-cases/web-checker-cases.txt` على حدة ثم اضغط Check inputs.
المتوقع: كلها NOT VERIFIED عدا الحالة الكاملة (COMPLETE، وليست PASS):
`discover 75 mm` لا يُحسب غطاءً، و`LL qa=500` لا يُحسب تحمل تربة،
وغياب `fy` يظهر missing رغم وجود `DL Fy=...`، وqa صفرية/سالبة،
وLL فارغ، وقيمتا qa متعارضتان — كلها تمنع COMPLETE.

نفس الحالات تعمل على قارئ الملفات: ضع `discover 75 mm` و`LL qa=500`
في ملف .txt وشغّله مع بقية الملفات؛ لن تُستخرج coverMm ولا qaKpa.

## 4) إغلاق الهبوط والمياه الجوفية (عند توفر تحقق خارجي)

أضف إلى ملف JSON أو spec.txt مع مرجع صريح، مثال:

```text
settlementVerifiedByEngineer = true
settlementVerificationRef = Geotech report GT-1 section 5
groundwaterVerifiedByEngineer = true
groundwaterVerificationRef = Geotech report GT-1 section 3
```

بدون المرجع يبقى الفحص NOT VERIFIED. مع المرجعين ونجاح الفحوص
المحسوبة يصبح Overall: PASS وكود الخروج 0.

## 5) دليل حزمة التحقق (اختياري، يحتاج Node)

```bash
cd validation-evidence && node test-validation.js
```

النتيجة عند إعادة التشغيل في 2026-12-12: **119 تأكيداً ناجحاً، 0 فشل**
(التشغيل الأصلي للحزمة كان 118). التفاصيل في `docs/VALIDATION.md`،
والحالات في `validation-evidence/validation/cases/`.

## أمثلة إضافية

```bash
python3 -m industrial_review_agent examples/regression.json --summary
python3 -m industrial_review_agent examples/warehouse-wind.json --summary
python3 -m industrial_review_agent examples/fail-undersized.json --summary
python3 -m industrial_review_agent examples/missing-inputs.json --summary
```
