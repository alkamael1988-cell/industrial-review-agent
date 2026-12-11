# Archil submission checklist

Deadline: **X post live by Mon Dec 14, 11:59pm PT = Tue Dec 15, 10:59am
Asia/Riyadh.** Official requirements: https://archil.com/holiday-hackathon

## Done locally (2026-12-11)
- [x] Agent v0.2: input gaps + footing checks + one-page report, verdict
      line, `--demo`, `--summary`, friendly errors
- [x] Two examples: regression (AUTO, matches Kotlin engine) and
      warehouse wind (MANUAL, sliding/overturning PASS)
- [x] Tests: 10/10 passing (`python3 -m unittest discover -s tests`)
- [x] `archil_run.py` integration prepared; `--dry-run` verified
- [x] README, video script, X post draft, this checklist

## Done live on Archil (2026-12-11)
- [x] Archil account created (Developer plan, $110 credit incl. $100
      hackathon credits); API key connected (region `aws-us-east-1`)
- [x] Live run on Archil: disk `industrial-review-agent` created in
      `aws-us-east-1`, 5 files uploaded, exec exit 0, both examples
      PASS (2250×2650×500 qmax 165.29/170; 2600×2600×600 bearing
      135.70/200), reports persisted on the disk — evidence in
      ARCHIL_RUN.md; README "How it uses Archil" updated

## Needs Omar
- [ ] Approve publishing the code publicly (nothing is public yet)
- [ ] Record + upload the YouTube demo (script in VIDEO_SCRIPT.md)
- [ ] Post on X from @amros4567 with real repo + video links

## Then, in order
- [ ] Create public GitHub repo `alkamael1988-cell/industrial-review-agent`,
      push, verify README renders and clone-and-run works
- [ ] Upload video (public or unlisted), copy link
- [ ] Replace placeholder links in X_POST.md, post, tag @archildata,
      add #ArchilHolidayHack — before the deadline
- [ ] Screenshot the live post as proof of entry

## After Archil
- [ ] Merry Shipmas (Dec 12–20): read free-form project files, extract
      gaps/conflicts, launch page, first real users
