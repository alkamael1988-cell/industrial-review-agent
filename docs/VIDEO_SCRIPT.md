# YouTube demo script — Industrial Review Agent (~90 seconds)

Record a screen capture with voice-over (Arabic or English; captions in
the other). Unlisted is acceptable if anyone with the link can watch.

**0:00–0:10 — Hook (face or title card)**
"I'm Eng. Omar Kamel, industrial projects consultant. Most AI demos
guess. Engineering review must not. This is my Industrial Review Agent,
built for the Archil Holiday Hackathon with Muse."

**0:10–0:30 — The problem**
Show a footing JSON. "A footing review starts with data: 14 load cases,
soil, materials. The agent first lists what's missing or ambiguous —
it never hides gaps behind silent defaults, and missing input never
produces PASS."

**0:30–0:55 — Demo 1: regression example**
Run: `python3 -m industrial_review_agent examples/regression.json`
Show the verdict line and checks table. "AUTO sizing picked
2250×2650×500 mm, soil pressure 165.3 of 170 kPa — matching my
Footing Design Pro engine, which I validated against my own manual
calculations: DL+CL+LL = 864.130 kN."

**0:55–1:15 — Demo 2: wind + honesty**
Run `--demo`, then show a wind case without explicit combinations
flipping to ⚠️ NOT_VERIFIED. "Wind, seismic, temperature: if the
engineer hasn't defined the combinations, the agent says NOT VERIFIED
instead of inventing an answer."

**1:15–1:30 — Archil + close**
Show `python3 archil_run.py` output / Archil console: "The project
data and reports live on an Archil disk, and the check runs on Archil
via disk.exec — reviews persist and can be shared with the team.
Repo and details in the description. Built with Muse."

## Upload checklist
- [ ] Title: "Industrial Review Agent — footing checks that never fake a PASS | Archil Holiday Hackathon"
- [ ] Description: repo link, how Archil is used, preliminary-aid disclaimer
- [ ] Visibility: public or unlisted (link-watchable)
- [ ] Thumbnail: verdict line screenshot
