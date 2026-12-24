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

## Execution mode (user, 2026-12-24): NO swarm, never exhaust usage, maximum quality
- One fresh worker at a time with a narrow brief; two only when both are short. Coordinator renders and judges between steps.
- Budget: `python3 Tools/usage.py <window start>`; 18M weighted per 5-hour window (limit was hit near 30M). Over budget: save, stop, wait for the scheduled check.
- Never resume old agents: their contexts reached 200-400k tokens, so each call costs far more. Start fresh from files; retire a worker at about 120k context.
- Order: body refit -> car assembly fixes -> approval renders -> Tokyo -> roads -> Swift core -> Mac app -> World libraries -> locations.

## Efficiency lessons
- 2026-12-24: 48 concurrent agents emptied a 5-hour window in about 10 minutes with no car body built. Nine agents emptied the next window in 80 minutes.
- Car-teardown workflow retired: w01 already triangulated the curves in Vehicle/body_interface.json. Location research resumes per place only when that place is being built.
- Never message a stopped agent just to inform it: that wakes it and spends tokens.

## Car defect list (coordinator review of first full assembly, 2026-12-24 12:46)
1. Body: arch and nose/tail FIXED. Still open: highlight swirl on doors, soft ducktail ends, small local misfits -> second body pass after look and aero
2. Paint reads as dark chrome; needs lighter frozen silver. Carbon lid and roof do not read as carbon. -> materials pass
3. Windscreen reflects as a solid silver patch; check glass and studio light. 4. Plate CYRUS too dim. 5. Dark mass hanging under the rear bumper.
6. Stray thin line near the wing in side view. 7. Studio floor looks brushed; want smooth satin. 8. Recheck aero, lights and details against the corrected cameras.
Render timing, idle machine: 832x541 at 32 samples takes 27 s plus 100 s build, so finals should be well under the 85-110 min first estimated.

## Next
Assemble car -> compare with photos -> targeted fix rounds on the worst defects -> approval renders -> user.

## Watch
- Side camera corrected 2026-12-24 (coordinator error: treated curved nose and tail as flat). Anything measured from the old one needs a recheck: body, aero, wheels, lights, details.
- Final 2560x1664 render estimated at 85-110 min per view here (extrapolated); reduce cost before the approval set.

## Unverified
Everything. No part has been integrated or accepted; no tests have been run.
