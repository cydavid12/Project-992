# Project 992

A moving desktop picture for one Mac. A silver Porsche 911 GT3 RS, seen from behind, drives through ten places. Each place lasts 144 minutes, so the ten fill one day, and the place follows the clock of the Mac. Between two places the car goes through a short tunnel. It works without the internet once it is set up, has no account, collects nothing, and costs nothing.

It is made for private use on the owner's own Mac. The films are not in this folder: your Mac makes them itself, once, with the free program Blender. That takes a long time.

**State on 24 December 2026: not ready to use.** See "What does not work" below before you spend time on it.

## What you need

- A Mac with an Apple chip (M1 or later) and macOS 14 or later. It was planned for 16 GB of memory.
- 50 GB of free space while the films are made.
- Blender 5.1.2 (free) and Apple's command line tools (free). The install guide says how to get both.

## What to type

Everything is typed in the Terminal program, inside this folder. The three guides give every step:

| Guide | For |
|---|---|
| [Handoff/INSTALL.md](Handoff/INSTALL.md) | Getting the app onto the Mac and making the films |
| [Handoff/RENDER-ON-MAC.md](Handoff/RENDER-ON-MAC.md) | What happens while the films are made, and what to do if it stops |
| [Handoff/REMOVE.md](Handoff/REMOVE.md) | Taking every file off the Mac again |

The short form, once Blender and the command line tools are there:

```
MacApp/build.sh --open      builds the app and starts it (a few minutes)
Tools/setup-mac.sh          checks the Mac, fetches free materials, shows an estimate, asks, then makes the films
```

## How long it takes

Nobody knows yet: **OPEN**. No film frame has been made on a Mac. `Tools/setup-mac.sh` makes three real frames first, prints an estimate in hours from them, and asks before it starts the long part. Expect many hours, possibly days. A MacBook Air has no fan and gets slower when warm, so its estimate is likely too low.

## How to stop

- Making films: press Ctrl-C in the Terminal window. Finished frames are kept. `Tools/render_mac.sh` goes on later from where it stopped.
- The wallpaper: click **992** in the menu bar, then **Quit**. **Pause** in the same menu freezes the picture without quitting.

## Using it

Click **992** in the menu bar:

- Previous, Pause, Next: change the place by hand. **Follow Mac time** returns to the clock.
- Mute or Unmute: the sound is off when the app first starts.
- Settings: Quiet mode, Show on all displays, Lower power, Pause on battery and in Low Power Mode, React to this Mac, Occasional events, Calendar dates, Birthday, Open at login, Open Scenes Folder.

The app changes nothing on the Mac by itself. It starts at login only if you switch on **Open at login**.

## What does not work

Checked by `python3 Tools/validate.py` and a rehearsal of `Tools/final_run.sh` on Linux; the full list is in [Handoff/FINAL-CHECKLIST.md](Handoff/FINAL-CHECKLIST.md).

- **No place can be made into a film yet.** None of the ten places has its scene file, so `Tools/setup-mac.sh` stops with nothing to render. Until then the app shows the normal desktop.
- **None of the special events is built** (150 are named, for example passing supercars, whales, aurora). The app plays without them.
- **Nothing has ever run on a Mac.** The app has not been compiled there; the film maker has only run on Linux with a plain test scene at tiny size.
- The app opens straight on the desktop: there is no preview window first.
- There is no quality choice in Settings.
- There is no single credits file yet; the credits are spread over several `sources.json` files (see Credits).

## OPEN: depends on your Mac, and nobody has seen it

How fast and how warm the Mac gets while it makes films; whether memory is enough; how smooth the wallpaper plays; battery use; what happens on sleep and wake, with a second display, on other screen shapes, in Low Power Mode and when the Mac is hot; whether the sound is in step; whether Open at login works. The logic for most of these passes its tests on Linux. That is not the same as having seen it on a Mac.

## Removing it

[Handoff/REMOVE.md](Handoff/REMOVE.md) lists every folder and ends with one command that shows whether anything is left.

## Credits and licences

- The car, the places, the roads, the people, the vehicles and all sound are original work of this project. The sound is made by calculation; nothing is recorded.
- Materials, plants, rocks and skies come from [Poly Haven](https://polyhaven.com) and are CC0 (free for any use). Fonts for signs are under the SIL Open Font Licence. Authors, pages and checksums: `World/*_sources.json`, `World/assets_sources.json`, `Locations/*/sources.json`.
- Nothing else is used: no paid material, no brand logos, no characters from films, comics or games.
- Porsche, 911 and GT3 RS are names of Dr. Ing. h.c. F. Porsche AG. This project is private, not for sale, and has no connection with that company.

## For people who work on it

`CLAUDE.md` is the entry point. Checks: `python3 Tools/validate.py` (a few seconds, no Blender). The single final test run: `Tools/final_run.sh` (once; `--rehearsal` to try it). Both are described in `Handoff/FINAL-CHECKLIST.md`.
