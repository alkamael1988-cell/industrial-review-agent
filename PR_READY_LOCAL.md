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
