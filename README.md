# Project 992

A living desktop picture for one Mac: a silver Porsche 911 GT3 RS, seen from behind, drives itself along a real 29.8 km loop through Miami. Ocean Drive, the causeways over Biscayne Bay, Brickell, downtown, Wynwood, Collins Avenue, and round again. Time of day, sun, moon and season are those of the clock; weather, traffic, people and events are different on every lap.

It is not a film. The Mac draws every picture itself, offline, with the free engine Godot 4.8 (Metal). Made for private use.

**State: in work, not finished.** What is done, what is open and what was really tested stands at the end of [Shared/STATE.md](Shared/STATE.md); the check of every agreed feature is [Runtime/teamb/audit.md](Runtime/teamb/audit.md).

## What you need

- A Mac with an Apple chip, macOS 13 or later, 16 GB of memory
- about 30 GB of free space while it is built
- Apple's command line tools (`xcode-select --install`), Godot 4.8 with its export templates, Python 3, Blender 5.1.2. All free

## Building and starting it

The steps and their order are in [Runtime/mac/ORDERS.md](Runtime/mac/ORDERS.md) (newest round first); the whole build takes one and a half to two hours. The last step makes the app, tests it and puts it into Applications:

```
Runtime/app/tools/make_app_mac.sh --install
```

Its last line says READY, or STOP with the reason.

## Using it

- It starts by itself, also after a restart of the Mac, and lies behind the icons. There is no menu and no Dock icon.
- Open the app a second time: a small panel with **Sound**, **Pause** and **Quit**. Sound is off at first.
- It becomes lighter by itself on battery, in Low Power Mode, when the Mac is hot, and stops drawing behind a full-screen app.
- Quit gives your own desktop picture back.

## Taking it off again

Quit it in the panel, move Project 992 from Applications to the Trash, and delete `~/Library/Application Support/Project 992 Wallpaper`.

## Where things are

| Folder | What |
|---|---|
| `Runtime/app` | the app: drive, camera, panel, weather, quality control, tests |
| `Runtime/worldgen`, `Runtime/facades`, `Runtime/places/miami`, `Runtime/streets` | the city, made from open map and height data |
| `Runtime/vehicle`, `Runtime/nature`, `Runtime/cast`, `Runtime/venue`, `Runtime/light` | Porsche and traffic, plants, people and events, shops and sound, light and lens |
| `Runtime/director` | traffic, signals, the plan of the drive and the events |
| `World`, `Vehicle`, `Effects`, `Audio`, `Locations`, `Sources`, `MacApp` | the earlier version, which rendered films with Blender; parts of it are still used as models |

## Sources and licences

Every outside material with its author and licence: [Runtime/ASSETS.csv](Runtime/ASSETS.csv) and [ASSET_MANIFEST.md](ASSET_MANIFEST.md). Map data © OpenStreetMap contributors (ODbL). The car, buildings, shop names and signs are own drawings. This project has no connection with Porsche AG; the name and shape of the car are used privately.
