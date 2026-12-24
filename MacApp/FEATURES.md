# What the app can do

Everything here works offline, asks for no permission and keeps its data on this Mac. Except for the trip log, which counts quietly
from the first drive, each extra stays off until you choose it.

**State of testing.** The rules behind every feature are unit tested on Linux. The windows, menus, video, graphics, keyboard and
Shortcuts code has **never been compiled or run on a Mac**. See the end of this page.

## In the menu
Previous, pause, next, mute, volume, drive mode, photo, trip log, settings and quit.

**Drive modes**
- *Automatic*: ten places in 24 hours, on your Mac's clock.
- *Stay in this place*: no change until you say so. Picking a place by hand does the same.
- *Road trip*: every installed place in turn, 3 to 60 minutes each (10 to begin with).
- *Calm*: fewer events, no hard acceleration, softer sound.
- *Show*: more events. Big moments stay rare and well apart.

**Trip log**: distance, visits, days and streaks, and a collection of every installed event, place by place. Events you have not seen
are silhouettes without a name; seen ones carry the date. Distance uses each scene's own speed data. Where a scene has none, the
distance is an estimate and the window says so.

**Photo**: holds the frame. Save the full-size picture (Pictures is suggested), or make it your desktop picture, which you see while
Project 992 is closed. Settings can put your earlier desktop picture back.

## In Settings
- **Looks**: Natural, Cinema, Film, Noir, Neon, Golden, with intensity.
- **Lens effects**: a rare drop in rain, a breath of mist in cold places, a soft flare where a scene marks the sun. Off with Reduce Motion.
- **View follows the pointer**: a very small shift. Offered only when a scene has depth data. Off with Reduce Motion.
- **Sleep timer**: 15 to 90 minutes; the sound fades, then the drive pauses.
- **Ambience timer**: work and rest intervals. The car is in a tunnel when an interval ends, if the place has tunnel scenes and no
  event or change of place is under way.
- **Corner display**: place, time, speed and gear on the desktop, under your windows. A dash means the scene has no speed data.
- **Other displays**: the same picture, or a place of their own. That uses more power, so all show one picture while the Mac saves power.
- **Shortcuts**: next, previous, pause, mute, drive mode, photo. None are set until you record them.

## Shortcuts app
Next place, choose place, choose mode, mute, photo mode.

## Screen saver
`MacApp/build-saver.sh` builds and installs it. It plays the installed scenes silently with your look, and changes nothing.

## Not proven yet
- **Never compiled**: everything in `Sources/Project992`, `Sources/P992Mac` and `Sources/P992Saver`. All files parse. The model, stage,
  players, compositor, wallpaper window, hot keys and saver were also type-checked against hand-made stand-ins for Apple's frameworks,
  which finds our own mistakes but not wrong assumptions about Apple's. The views, the Shortcuts actions, sound output and system
  signals were only parsed.
- **Shader**: its picture code ran on a Linux processor through a C++ stand-in, on two still images. Never on a Mac's graphics; frame
  time and battery use were not measured.
- **Shortcuts app**: the actions appear only if the app contains `Metadata.appintents`. `build.sh` does not make it yet; Apple's tool for
  it comes with Xcode, not with the command line tools.
- **Screen saver**: whether macOS lets it read the scenes folder and load this kind of library is an assumption.
- **Scenes**: the manifest schema and `Tools/pack_common.py` do not know the `sun` field yet, so no pack can mark the sun.
