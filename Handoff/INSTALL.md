# Installing Project 992 on your Mac

**Read this first.** On 24 December 2026 none of this has been done on a Mac by anyone, and none of the ten places can be made into a film yet (see "What does not work" in the README). The steps are written from the scripts themselves. Where the result on a real Mac is not known, it says **OPEN**.

Nothing here installs programs behind your back, changes a system setting or switches on a login item. You can stop at any step.

## What you need

| | |
|---|---|
| Mac | Apple chip (M1 or later), macOS 14 or later |
| Memory | Planned for 16 GB. With less, the script warns and the films may fail |
| Free space | 50 GB while the films are made, about 65 GB for a 4K display. Afterwards about 13 GB for all ten places, 25 GB at 4K |
| Power | Plugged in, lid open, air around it |
| Internet | Only for the downloads in steps 1 to 3 and the free materials in step 5 |

## Step 1: open Terminal in this folder

1. Open **Terminal** (press Command-Space, type `Terminal`, press Return).
2. Type `cd ` (with a space after it), drag the project folder from Finder into the Terminal window, press Return.

Every command below is typed there. A command is finished when the line with `%` comes back.

## Step 2: Apple's command line tools (about 10 minutes, once)

```
xcode-select --install
```

A window asks to install; agree and wait. If it says they are already installed, go on.

## Step 3: Blender 5.1.2 (about 5 minutes, once)

1. Download the file for **macOS Apple Silicon** from https://download.blender.org/release/Blender5.1/ (the name ends in `macos-arm64.dmg`).
2. Open it and drag Blender to Applications.
3. Open Blender once, then quit it. It must be version 5.1.2 exactly; another version is refused.

## Step 4: build and start the app (a few minutes; exact time OPEN)

```
MacApp/build.sh --open
```

What it does: checks the Mac, builds the app, makes the sounds, signs the app for this Mac only, copies it to the `Applications` folder inside your home folder, and starts it.

What you should see: **992** in the menu bar. The desktop looks the same as before, because there are no films yet.

If it stops, it prints one line that begins with `error:` and says what to do. The full log is `cache/app/build.log`.
**Shortcuts app:** the actions for it (next place, mute, photo and so on) are added only if Apple's large Xcode program is installed. Without it the app says
"Built without actions for the Shortcuts app", and everything else works. You do not need Xcode for anything else.

**OPEN:** this build has never been tried on a Mac. The first try may fail with a message nobody has seen yet.

## Step 5: make the films (many hours; exact time OPEN)

```
Tools/setup-mac.sh
```

1. It checks the Mac and free space.
2. It reads the pixel size of your main display and prints which one it chose. The films are made in that size, so that nothing looks pixelated. If the
   wallpaper is for another display, connect it and make it the main one first, or add `--size 3840x2160` (its width and height). More: "Picture size" in
   [RENDER-ON-MAC.md](RENDER-ON-MAC.md).
3. It builds the screen saver. If that fails, the rest goes on. `--no-saver` leaves it out.
4. It downloads the free materials (CC0, from Poly Haven) into `cache/` inside this folder.
5. It makes three real frames and prints an estimate in hours.
6. It asks `Start? [a/b/N]`. Type `a` for everything, `b` for the places without the extra events, or just Return to stop here.

To see only the display size and the estimate, without the question: `Tools/setup-mac.sh --check`

While it runs:

- **Stop** at any time with Ctrl-C. Nothing finished is lost.
- **Go on** later with `Tools/render_mac.sh`.
- **How far is it?** `Tools/render_mac.sh status` in a second Terminal window.
- Each place appears in the wallpaper as soon as its own film is finished.

More about this step, and a table of messages: [RENDER-ON-MAC.md](RENDER-ON-MAC.md).

## Step 6: use it

Click **992** in the menu bar. Sound is off at first: choose Unmute if you want it. To have it start with the Mac, open Settings in that menu and switch on **Open at login**. Nothing else needs to be set.

To start it again after quitting: open the `Applications` folder in your home folder and double-click **Project 992**, or type

```
open ~/Applications/Project\ 992.app
```

## Where things are put

| What | Where |
|---|---|
| The app | `Applications/Project 992.app` in your home folder |
| The screen saver, if built | `Library/Screen Savers/Project 992.saver` in your home folder |
| Finished films and the app's settings | `Library/Application Support/Project992` in your home folder |
| Downloads, frames in work, build files | `cache/` and `.build/` inside the project folder |

Nothing is written anywhere else by the project's own scripts. What macOS itself may store for the app is listed in [REMOVE.md](REMOVE.md).

## If something goes wrong

| What you see | What to do |
|---|---|
| `this script runs on the Mac` | You are on another kind of computer |
| `macOS 14 or later is needed` | Update macOS, or this Mac cannot run it |
| `Apple's command line tools are missing` | Step 2 |
| `Blender 5.1.2 was not found` | Step 3; check the version number |
| `the wallpaper is running` | Click 992, Quit, and run the command again |
| `... GB are free and 50 GB are needed` | Make room and run the same command again |
| `0 of 10 can be rendered` or `NOT READY: no scene.py` | The places are not finished in this version. Nothing you can do |
| macOS says the app is from an unidentified developer | OPEN: not seen yet. It is signed for local use only; in Finder, right-click the app and choose Open |

## Removing it

[REMOVE.md](REMOVE.md).
