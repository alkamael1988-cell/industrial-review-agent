# How this project uses Archil

Researched 2026-12-11 from official sources:
[hackathon page](https://archil.com/holiday-hackathon) ·
[Python SDK on PyPI](https://pypi.org/project/archil/) (docs at docs.archil.com).

## Hackathon requirements (official)
All four before the deadline — **X post live by Dec 14, 11:59pm PT**
(= **Tue Dec 15, 10:59am Asia/Riyadh**):
1. **Built on Archil** — disks, sandboxes or tool calls; any part counts.
   Mention how you used it in the README and the video.
2. **Public GitHub repo** with a README saying what it does and how to run it.
3. **Public YouTube video** (unlisted is fine if link-watchable).
4. **X post** linking repo + video, tagging @archildata, #ArchilHolidayHack.
   The post is the entry.
Entry is free; joining (sign in with GitHub/Google) adds $100 in credits.
Build something new during the hackathon; libraries and your own existing
tools are fine. Judged on usefulness, creativity, quality; a clear demo
video helps.

## Our integration: disk + serverless exec
`archil_run.py` (repo root) is the integration, ready to run:
- Creates/reuses a disk named `industrial-review-agent`.
- Uploads the agent (pure stdlib Python) and both examples to the disk
  via the object API (`disk.put_object`). Payload is 6 files, including
  `industrial_review_agent/project_files.py` — `__main__` imports it at
  startup, so the agent does not start in a clean environment without it.
- Runs the checks **on Archil** via `disk.exec(...)` — a fresh microVM
  with the disk mounted at `/mnt/archil` — and writes both reports back
  onto the disk, so reviews persist between calls and can be shared.
- Exit codes: the agent exits 1 for a FAIL / NOT_VERIFIED verdict with
  the report still written (regression is currently NOT_VERIFIED), 2 for
  input errors. The run command accepts exit 0/1 only when a fresh,
  non-empty report with the Overall verdict was actually generated, so
  regression's expected exit 1 does not block warehouse-wind, while a
  real run error (exit >1, or no valid report) still aborts.

```bash
pip install archil
export ARCHIL_API_KEY="key-..."        # Archil console, after joining
export ARCHIL_REGION="aws-us-east-1"   # your disk's region
python3 archil_run.py --dry-run        # plan only, no API calls
python3 archil_run.py                  # real run on Archil
```

Verified locally: `--dry-run` prints the exact plan.

## ✅ Live run completed 2026-12-11

The owner's Archil account (Developer plan, $110 credit) is connected
with an API key saved in Muse's credential vault as `custom.archil`.
A surrogate-based helper
(`~/workspace/custom-connectors/custom.archil/bin/archil_api.py`, outside
this repo) calls `GET/POST /api/disks` and `POST /api/exec` on
`control.green.us-east-1.aws.prod.archil.com`; because the S3 object API
host is not registered for the saved credential, it embeds the payload
files base64-encoded in the exec command and writes them onto the disk.

Result: disk **`industrial-review-agent`** created in
**`aws-us-east-1`**, **5 files** uploaded, exec **exit code 0**, both
examples **PASS** on Archil — regression AUTO **2250×2650×500 mm**,
qmax **165.29/170 kPa**; warehouse wind MANUAL **2600×2600×600 mm**,
bearing **135.70/200 kPa** — and both reports persist on the disk.
(The first saved key had returned HTTP 401; reconnecting with a fresh
full key fixed it the same evening.) Full log:
[ARCHIL_RUN.md](ARCHIL_RUN.md). (Historical 2026-12-11 verdicts;
current sample verdict is ⚠️ NOT VERIFIED — computed checks PASS,
Settlement/Groundwater not performed. See [V2.md](V2.md).) Record this run for the demo video.
