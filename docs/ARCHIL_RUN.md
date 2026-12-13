# Archil live run — evidence log

Date: 2026-12-11 (Asia/Riyadh evening)

## ✅ Live run succeeded

With a fresh API key reconnected in Muse's credential vault
(`custom.archil`, bearer, region `aws-us-east-1`), the project ran
**live on Archil**:

- **Disk created:** `industrial-review-agent` in region `aws-us-east-1`
- **Files uploaded:** 5 payload files (agent package + both examples),
  written onto the mounted disk at `/mnt/archil/industrial-review-agent`
- **Exec:** ran on Archil via the exec API (`python:3.13` microVM,
  disk mounted at `/mnt/archil`) — **exit code 0**
- **Example 1 — regression (AUTO):** ✅ PASS — footing
  **2250×2650×500 mm**, soil bearing qmax **165.29 / 170 kPa**
- **Example 2 — warehouse wind (MANUAL):** ✅ PASS — footing
  **2600×2600×600 mm**, soil bearing **135.70 / 200 kPa**
- **Reports:** both Markdown reports were generated on Archil and
  persist on the disk under
  `/mnt/archil/industrial-review-agent/reports/`, so reviews survive
  between calls and can be shared.

> **Historical record (2026-12-11).** Those PASS verdicts predate the
> 2026-12-12 validation fixes and settlement/groundwater rule. Current
> verdicts: regression/sample ⚠️ NOT VERIFIED (2 checks not performed)
> · computed: 10 PASS / 3 NA; warehouse computed NOT_VERIFIED.
> See `docs/V2.md`.

This satisfies the hackathon's "built on Archil" requirement (disk +
serverless exec). Record this run (terminal output / console
screenshot) for the demo video.

## How it ran

- Helper: `~/workspace/custom-connectors/custom.archil/bin/archil_api.py`
  (outside this repo; it uses the `custom.archil` dynamic-credential
  surrogate, so the real API key is never read, stored in a file or
  environment variable, or logged).
- Endpoints from the official Archil docs (docs.archil.com):
  - `GET /api/disks` and `POST /api/disks` on
    `control.green.us-east-1.aws.prod.archil.com` (region `aws-us-east-1`)
  - `POST /api/exec` with `disks` map, `command`, `baseImage: python:3.13`
- File upload: the S3 object API lives on a different host
  (`s3.green.us-east-1.aws.prod.archil.com`) that is not registered for
  the saved credential, so the helper embeds the five payload files
  base64-encoded inside the exec command and writes them onto the
  mounted disk, then runs `--demo` and both example reports there.
- `archil_run.py` in the repo root is the equivalent integration for
  anyone running with their own `ARCHIL_API_KEY`/`ARCHIL_REGION`
  (`--dry-run` prints the exact plan with no API calls).

## Earlier attempt (for the record)

The first saved key was rejected: `GET /api/disks` returned
**HTTP 401 Unauthorized** (retried once, same result), so no disk was
created then. Reconnecting with a fresh key copied in full from the
Archil console (region `aws-us-east-1`) fixed it, and the run above
completed successfully the same evening.
