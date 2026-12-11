"""Run the Industrial Review Agent on Archil (disk + serverless exec).

Prepared for the Archil Holiday Hackathon. This is how the project uses
Archil: the project JSON and the generated report live on an Archil disk,
and the check itself runs in an Archil-managed microVM via ``disk.exec``
with the disk mounted at /mnt/archil — so reviews persist between calls
and can be shared across a team.

Setup (owner only — needs an Archil account; joining the hackathon at
https://archil.com/holiday-hackathon adds $100 in credits):

    pip install archil
    export ARCHIL_API_KEY="key-..."      # from the Archil console
    export ARCHIL_REGION="aws-us-east-1" # region of your disk
    python3 archil_run.py --dry-run      # print the plan, call nothing
    python3 archil_run.py                # create/reuse disk, upload, run

Nothing here runs without ARCHIL_API_KEY, and --dry-run never calls the
API. No credentials are stored in this repo.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DISK_NAME = "industrial-review-agent"
REMOTE_DIR = "/mnt/archil/industrial-review-agent"
# Files the agent needs on the disk (pure stdlib Python, no deps to install).
PAYLOAD = [
    "industrial_review_agent/__init__.py",
    "industrial_review_agent/__main__.py",
    "industrial_review_agent/engine_port.py",
    "examples/regression.json",
    "examples/warehouse-wind.json",
]
RUN_CMD = (
    f"cd {REMOTE_DIR} && "
    "python3 -m industrial_review_agent --demo && "
    "python3 -m industrial_review_agent examples/regression.json "
    "-o reports/regression-report.md && "
    "python3 -m industrial_review_agent examples/warehouse-wind.json "
    "-o reports/warehouse-wind-report.md && ls -la reports"
)


def plan() -> str:
    lines = [
        "Archil run plan (dry-run — no API calls made):",
        f"  disk name : {DISK_NAME} (created if missing, reused otherwise)",
        f"  region    : {os.environ.get('ARCHIL_REGION', '(unset — set ARCHIL_REGION)')}",
        "  upload    : " + ", ".join(PAYLOAD),
        f"  exec      : {RUN_CMD}",
        "  result    : reports persist on the disk at "
        f"{REMOTE_DIR}/reports/",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true",
                    help="print the plan and exit without calling Archil")
    args = ap.parse_args(argv)
    if args.dry_run:
        print(plan())
        return 0
    if not os.environ.get("ARCHIL_API_KEY"):
        print("error: set ARCHIL_API_KEY (Archil console) and ARCHIL_REGION, "
              "or use --dry-run", file=sys.stderr)
        return 2
    try:
        import archil
    except ImportError:
        print("error: pip install archil first", file=sys.stderr)
        return 2

    # Reuse the named disk if it exists so reports accumulate across runs.
    disk = next((d for d in archil.list_disks()
                 if getattr(d, "name", None) == DISK_NAME), None)
    if disk is None:
        disk = archil.create_disk(name=DISK_NAME).disk
        print(f"created disk {disk.id}")
    else:
        print(f"reusing disk {disk.id}")

    for rel in PAYLOAD:
        disk.put_object(f"industrial-review-agent/{rel}",
                        (ROOT / rel).read_bytes())
    print(f"uploaded {len(PAYLOAD)} files")

    proc = disk.exec(RUN_CMD, stream=True)
    for chunk in proc.output():
        sys.stdout.buffer.write(chunk.data)
    code = proc.wait().exit_code
    print(f"\nArchil exec exit code: {code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
