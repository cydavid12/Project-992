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

## Running
- w01-w06, w08 car parts; w07 studio and approval renders; w09 Tokyo set; w10 effects; w11 Swift core; w12 Mac app and audio
- w13-w22 location data packs; w23-w29 World libraries; w30 Motion; w31 pack pipeline; w32 validators and handoff
- Workflow car-teardown: measured specs -> Shared/measure/. Workflow location-research: Tokyo run plus a run for the other nine (Tools/workflows/location-research.js, args.places)

## Next
Assemble car -> compare with photos -> targeted fix rounds on the worst defects -> approval renders -> user.

## Watch
- Camera solves copied from w07 scratch (ba.py) by measuring agents were provisional; recheck specs against Shared/ref_cameras.json once published.

## Unverified
Everything. No part has been integrated or accepted; no tests have been run.
