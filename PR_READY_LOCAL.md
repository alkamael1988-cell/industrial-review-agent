# PR-ready (LOCAL ONLY — do not publish before Omar review)

Files to add/update on a branch from main@69bb814:
- industrial_review_agent/__main__.py (multi-file CLI, unified verdict)
- industrial_review_agent/project_files.py (reader; zero-dimension conflicts)
- industrial_review_agent/engine_port.py (verify diff vs main before upload)
- web/index.html (pedestal 0x0 + duplicate DL/LL rejection)
- docs/index.html (same checker patch applied to live demo page)
- tests/test_agent.py, tests/test_project_files.py, tests/test_web_checker.py
- examples/project-sample/{loads.csv,spec.txt,geotech.pdf,geotech.txt,geotech-conflict.txt}
- examples/fail-undersized.json, examples/missing-inputs.json
- reports/project-sample-review.md
- README.md, docs/V2.md, RUN_AR.md (41 tests, conflict command)

Sound:    python3 -m industrial_review_agent examples/project-sample/loads.csv examples/project-sample/spec.txt examples/project-sample/geotech.pdf --summary
Conflict: python3 -m industrial_review_agent examples/project-sample/loads.csv examples/project-sample/spec.txt examples/project-sample/geotech.pdf examples/project-sample/geotech-conflict.txt --summary
Tests:    python3 -m unittest discover -s tests -v   # Ran 41 tests OK

## External review fixes 2026-12-14 (LOCAL ONLY — awaiting Omar approval to publish)
- UTF-8 stdio (Windows cp1252), safe numeric conversion ("abc" -> NOT_VERIFIED)
- tests/test_parity.py (Python/JS, 20 validation cases + MANUAL examples)
- tests/test_review_2026_12_14.py (encoding, abc, cb, rho_min, biaxial FS, web wording)
- cb=min(cover+db/2, spacing/2) ACI 25.4.2.3; rho_min=max(0.0014,0.0018*420/fy) ACI 24.4.3.2
- Biaxial overturning FS; web quick-check scope wording
- .github/workflows/tests.yml (Ubuntu+Windows), LICENSE (MIT)
- validation-evidence engine.js + embedded copies in 3 HTML files; mobile preset cards refreshed
- Tests: 51 Python OK; JS validation 119/119; verdict/MANUAL 28/28; presets 26/26
- NOT done (needs Omar approval / GitHub): publish, close/update issue #4
