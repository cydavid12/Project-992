# Project 992
Private-use offline macOS wallpaper: one photoreal Porsche 992 GT3 RS on ten connected 144-minute drives. This GitHub repo is PUBLIC.

- **Resume here:** `python3 Tools/status.py`, then `Shared/STATE.md` (decisions, gates, next action). Do not restart finished work.
- **Interfaces and quality bar:** `Shared/CONTRACT.md`. Location and World work also follows `Shared/WAVE2.md`. World APIs: `World/*_API.md`. Swift API: `Sources/P992Core/API.md`.
- **Tasks:** `Shared/tasks.json` (owners, dependencies, acceptance, status, evidence); `Shared/queue.json` keeps all 320 assignments. Only the coordinator edits either.
- **Symbol index:** `python3 Tools/status.py --index [word]`. Search before reading; read only the parts you need.
- **Blender** runs only through `Tools/bl light|heavy|bg`.
- **Save and push:** `Tools/checkpoint.sh "message"` (pushes the current branch; location workers use their own `loc/<slug>` branch and `Shared/LOCATION_WORKER.md`). It refuses secrets, personal data, media and Porsche photos.
- **Usage:** see the latest USAGE RULES in STATE.md; check `Tools/usage.py` (local agents only; cloud sessions are not counted).
- Quality is never traded for tokens: no placeholders presented as finished, no invented test results. The full final test protocol runs once, at the end.
- No paid inference, no OpenAI/codex tools. Never touch the unrelated foltren repo.
