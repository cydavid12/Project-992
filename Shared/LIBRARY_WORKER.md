# Library worker rules (one cloud session per shared library)
You build ONE shared library for Project 992, a photoreal animated wallpaper of a silver Porsche 911 GT3 RS seen from a chase camera in ten places. Branch `lib/<name>`; the coordinator merges it.

1. `git checkout -B lib/<name> origin/main`, then `Tools/setup-worker.sh`. Read CLAUDE.md, Shared/CONTRACT.md, Shared/EVENTS.md, the last 150 lines of Shared/STATE.md, the rows of Shared/COVERAGE.md for your area, and the API documents your task names.
2. Edit only the files your task gives you. Report bugs in other files instead of fixing them.
3. Everything depends on the frame number only (any frame can be rendered alone), is deterministic, closes over a 60 s loop where it runs all the time, and is light: instancing, detail by distance.
4. Original designs only: no brands, logos, or characters copied from film, comics or games. Assets only CC0 Poly Haven through Tools/fetch_polyhaven.py. Sound: original synthesis only.
5. It must look or sound real at its true viewing distance. Judge your own renders critically and fix the worst first; nothing toy-like or game-like.
6. Machine and budget: 4 cores, 15 GB; Blender only through `Tools/bl`; previews 640-960 px; no render over 15 minutes; about 60 tool calls; no spawned agents or other sessions; no paid services.
7. Save with `P992_SESSION_URL=<your session link> Tools/checkpoint.sh "message"` on your branch. Never push to main, open a pull request or force-push. Public repository: no personal data, no reference photos.
8. Finish with an API document (short, with one usage example), one JPEG sheet under 900 kB in `Handoff/renders/<name>/` if it is visual, and a report under 200 words in the API document: what works, what is wrong or never checked, measured memory and time. Push, then stop. No placeholders presented as finished, no invented results.
