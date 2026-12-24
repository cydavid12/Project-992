# Project 992 state (coordinator-owned; the one resume file)
**Goal:** private offline Mac wallpaper, ten connected drives, one photoreal 992 GT3 RS. Master prompt: user upload (not stored here). Rules: CONTRACT.md, WAVE2.md. Assignments: queue.json.

## Gates
1. Porsche: rear 3/4, side, front 3/4 renders shown to the user. User pre-approved all stages on 2026-12-24 before seeing renders: show them, but do not wait. Our own quality bar still applies.
2. Tokyo stills shown to the user (same rule).
3. Other nine locations. Final test protocol runs once, at the end, by the coordinator only.

## Decisions
- Car is original geometry: "free" online GT3 RS models have contradictory licences for identical meshes.
- User's instructions override the brief on worker count and on pre-approval renders. No paid inference, no OpenAI/codex.
- Workers run on Claude; no NVIDIA provider or Codex exists in this environment.
- Never touch the unrelated foltren repo. User approved pushing to the PUBLIC cydavid12/Project-992 (2026-12-24). Scan staged files for secrets, personal data and third-party photos before every push.
- Porsche photos are reference only and stay outside the repo.
- Rendering: 4 CPU cores, no GPU. heavy=1 slot, light=3, bg=1. Mac target cannot be compiled or tested here.
- Token policy: no premature work behind gates; smaller models for lookup tasks; short structured results; no duplicate reviews.

## Waves (status in tasks.json)
1. Car w01-w08 and the Tokyo set w09. 2. As each finishes, start by priority: w10, w23, w11, w30, w22, w12, then World libraries, then location packs, then w31/w32.
Resume a paused worker with SendMessage to its owner ID; its files on disk are its progress.

## Efficiency lessons
- 2026-12-24: 48 concurrent agents emptied a 5-hour window in about 10 minutes with no car body built. Run about 9, critical path first.
- Car-teardown workflow retired: w01 already triangulated the curves in Vehicle/body_interface.json. Location research resumes per place only when that place is being built.
- Never message a stopped agent just to inform it: that wakes it and spends tokens.

## Next
Assemble car -> compare with photos -> targeted fix rounds on the worst defects -> approval renders -> user.

## Watch
- Side camera corrected 2026-12-24 (coordinator error: treated curved nose and tail as flat). Anything measured from the old one needs a recheck: body, aero, wheels, lights, details.
- Final 2560x1664 render estimated at 85-110 min per view here (extrapolated); reduce cost before the approval set.

## Unverified
Everything. No part has been integrated or accepted; no tests have been run.
