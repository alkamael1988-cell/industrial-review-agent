# مراجعة محلية — Industrial Review Agent (لا نشر قبل مراجعة عمر)

## أمر التشغيل (حالة سليمة)
```
python3 -m industrial_review_agent examples/project-sample/loads.csv examples/project-sample/spec.txt examples/project-sample/geotech.pdf --summary
```
النتيجة: Overall: NOT_VERIFIED (2 checks not performed) · computed: 10 PASS / 3 NA · 2250×2650×500 mm · 0 conflicts · 0 gaps (exit 1 متوقع: الهبوط/المياه غير منفذة)

## حالة متعارضة
```
python3 -m industrial_review_agent examples/project-sample/loads.csv examples/project-sample/spec.txt examples/project-sample/geotech.pdf examples/project-sample/geotech-conflict.txt --summary
```
النتيجة: Overall: NOT_VERIFIED · 1 conflicts · 0 gaps (exit 1)

## الاختبارات
```
python3 -m unittest discover -s tests -v
```
النتيجة من نسخة نظيفة قبل الضغط: Ran 41 tests — OK. وأمر JSON القديم examples/regression.json يعمل (NOT_VERIFIED، computed 10 PASS / 3 NA).

## الملفات المعدلة/المضافة للمراجعة
- industrial_review_agent/__main__.py
- industrial_review_agent/project_files.py
- industrial_review_agent/engine_port.py
- web/index.html
- docs/index.html
- tests/test_agent.py
- tests/test_project_files.py
- tests/test_web_checker.py
- examples/project-sample/loads.csv
- examples/project-sample/spec.txt
- examples/project-sample/geotech.pdf
- examples/project-sample/geotech.txt
- examples/project-sample/geotech-conflict.txt
- examples/fail-undersized.json
- examples/missing-inputs.json
- reports/project-sample-review.md
- README.md
- docs/V2.md
- RUN_AR.md

## قائمة ملفات ZIP (69 ملفاً مع هذا الملف)
- itignore
- _READY_LOCAL.md
- ADME.md
- N_AR.md
- chil_run.py
- cs/ARCHIL.md
- cs/ARCHIL_RUN.md
- cs/SUBMISSION_CHECKLIST.md
- cs/V2.md
- cs/VALIDATION.md
- cs/VIDEO_SCRIPT.md
- cs/X_POST.md
- cs/index.html
- ge-cases/web-checker-cases.txt
- amples/EXAMPLE.md
- amples/fail-undersized.json
- amples/missing-inputs.json
- amples/project-sample/geotech-conflict.txt
- amples/project-sample/geotech.pdf
- amples/project-sample/geotech.txt
- amples/project-sample/loads.csv
- amples/project-sample/spec.txt
- amples/regression.json
- amples/warehouse-wind.json
- dustrial_review_agent/__init__.py
- dustrial_review_agent/__main__.py
- dustrial_review_agent/engine_port.py
- dustrial_review_agent/project_files.py
- ports/project-sample-review.md
- ports/regression-report.md
- ports/warehouse-wind-report.md
- sts/test_agent.py
- sts/test_project_files.py
- sts/test_web_checker.py
- lidation-evidence/engine.js
- lidation-evidence/footing-design-pro-desktop.html
- lidation-evidence/footing-design-pro-mobile.html
- lidation-evidence/index.html
- lidation-evidence/test-presets.js
- lidation-evidence/test-validation.js
- lidation-evidence/test-verdict-manual.js
- lidation-evidence/validation/baseline-before.json
- lidation-evidence/validation/cases/EXT-01.json
- lidation-evidence/validation/cases/RC-01-missing-LL-fy.json
- lidation-evidence/validation/cases/RC-01.json
- lidation-evidence/validation/cases/RC-02-Mz-reversed.json
- lidation-evidence/validation/cases/RC-02.json
- lidation-evidence/validation/cases/RC-03-AUTO-bearing-only.json
- lidation-evidence/validation/cases/RC-03-MANUAL-2300.json
- lidation-evidence/validation/cases/ST-00-A.json
- lidation-evidence/validation/cases/ST-00-B.json
- lidation-evidence/validation/cases/ST-01-Mz270.json
- lidation-evidence/validation/cases/ST-01-Mz810.json
- lidation-evidence/validation/cases/ST-01.json
- lidation-evidence/validation/cases/ST-02-error-injection.json
- lidation-evidence/validation/cases/ST-02.json
- lidation-evidence/validation/cases/ST-03-N0-limit.json
- lidation-evidence/validation/cases/ST-03.json
- lidation-evidence/validation/cases/ST-04.json
- lidation-evidence/validation/cases/ST-05-precombined-Cminus.json
- lidation-evidence/validation/cases/ST-05-precombined-Cplus.json
- lidation-evidence/validation/cases/ST-05.json
- lidation-evidence/validation/make-reports.js
- lidation-evidence/validation/reports/RC-01-report.html
- lidation-evidence/validation/reports/RC-01-report.pdf
- lidation-evidence/validation/reports/ST-02-report.html
- lidation-evidence/validation/reports/ST-02-report.pdf
- b/index.html
- REVIEW_AR.md
