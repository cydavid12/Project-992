"""The size the pictures are rendered at: the true pixels of the Mac's main display, chosen once and kept in cache/render/picture.json.

Tools/render_mac.sh size                     read the displays, choose, and say what was chosen
Tools/render_mac.sh size --size 3024x1964    choose by hand; `--size auto` goes back to the main display
"""
import glob
import json
import math
import os
import subprocess

from pack_common import BASE_KINDS, PICTURE, PrepError, read_json_or, write_json

MOST = (3840, 2160)                                       # "4K"; larger displays get the largest picture of their shape with as many pixels
SAFE = 1440 / 1664                                        # Framing.smallestCrop: the app never cuts away more than this
NARROW = 1.25                                             # below this shape (turned displays) the app shows a wide picture with the desktop above and below


def parse(text):
    try:
        w, h = map(int, text.lower().split("x"))
    except ValueError:
        w = h = 0
    if w < 64 or h < 64 or w % 2 or h % 2:
        raise PrepError("--size needs two even numbers, for example 2560x1664, or auto")
    return w, h


def fit(w, h):
    """(size, sentence or None) for a display of w x h true pixels. The sentence says what could not be met."""
    even = lambda v: int(v) // 2 * 2
    if w / h < NARROW:
        w2 = math.ceil(w / SAFE / 2) * 2
        size, why = (w2, even(w2 * PICTURE[1] / PICTURE[0])), "this display stands upright; the wallpaper fills its width and leaves the desktop visible above and below"
    else:
        size, why = (even(w), even(h)), None
    if size[0] * size[1] > MOST[0] * MOST[1]:
        k = math.sqrt(MOST[0] * MOST[1] / (size[0] * size[1]))
        small = tuple(even(v * k + 1e-6) for v in size)
        why = (why + ". Also: " if why else "") + (f"{size[0]}x{size[1]} is more than 4K ({MOST[0]}x{MOST[1]}). To keep the rendering possible the pictures are made at {small[0]}x{small[1]} and the app "
                                                   f"enlarges them {size[0] / small[0]:.2f} times, smoothly but softer than the display could show")
        size = small
    return size, why


def displays(tool):
    r = subprocess.run([tool, "displays"], capture_output=True, text=True)
    if r.returncode:
        raise PrepError("the displays could not be read: " + r.stderr.strip()[:300] + ". Choose by hand: Tools/render_mac.sh size --size 2560x1664")
    return json.loads(r.stdout)


def name(d):
    return ("built-in" if d["builtin"] else "external") + " display"


def from_displays(found):
    """(size, lines to print) for the main display, the one with the menu bar."""
    if not found:
        raise PrepError("macOS reports no display. Choose by hand: Tools/render_mac.sh size --size 2560x1664")
    main = next((d for d in found if d["main"]), found[0])
    size, why = fit(*main["native"])
    out = [f"{name(d)}: {d['native'][0]}x{d['native'][1]} pixels" + (" (main, CHOSEN)" if d is main else "") for d in found]
    if why:
        out.append("NOTE: " + why)
    if main["drawn"] != main["native"]:
        half = "x".join(str(v // 2) for v in main["native"])
        out.append(f"NOTE: macOS now draws {main['drawn'][0]}x{main['drawn'][1]} pixels for this display and rescales everything, windows and wallpaper alike, to its real {main['native'][0]}x{main['native'][1]}. "
                   f"For exact pixels choose the size {half} in System Settings, Displays, if it is offered.")
    if len(found) > 1:
        out.append("Another display shows the same films, enlarged or reduced if it has other pixels. To render for that one: Tools/render_mac.sh size --size WIDTHxHEIGHT")
    return size, out


def saved(work):
    d = read_json_or(os.path.join(work, "picture.json"), None)
    return tuple(d["size"]) if d else None


def by_hand(work):
    return read_json_or(os.path.join(work, "picture.json"), {}).get("by_hand", False)


def begun(work):
    """{(width, height)} of everything rendered so far."""
    out = set()
    for p in glob.glob(os.path.join(glob.escape(work), "*", "sources.json")):
        home = os.path.dirname(p)
        if any(glob.glob(os.path.join(glob.escape(home), k, "frames", "*.png")) or os.path.exists(os.path.join(home, k, "done.json")) for k in BASE_KINDS):
            out.add(tuple((read_json_or(p, {}).get("look") or {}).get("size", ())))
    return out - {()}


def choose(work, wanted, read):
    """(size, lines). `wanted` is None, "auto" or a size by hand; `read` returns the displays. Work that has begun is never resized by itself."""
    old, there = saved(work), begun(work)
    if wanted and wanted != "auto":
        size, lines = parse(wanted), ["chosen by hand"]
        if size[0] * size[1] > MOST[0] * MOST[1]:
            raise PrepError(f"{wanted} is more than 4K; the largest picture of this shape is {'x'.join(map(str, fit(*size)[0]))}")
    elif not wanted and by_hand(work):
        size, lines = old, ["chosen by hand earlier; Tools/render_mac.sh size --size auto goes back to the main display"]
    else:
        size, lines = from_displays(read())
        if old and old != size and there and wanted != "auto":
            lines.append(f"NOTE: rendering has begun at {old[0]}x{old[1]}, so that size stays. To change it: Tools/render_mac.sh size --size auto, then Tools/render_mac.sh run --fresh")
            size = old
    if any(t != size for t in there):
        lines.append(f"NOTE: some places are already rendered at {', '.join('x'.join(map(str, t)) for t in sorted(there) if t != size)}. Sizes are never mixed inside a place: "
                     "each of them stops until you add --fresh, which renders it again from the start.")
    write_json(os.path.join(work, "picture.json"), dict(size=list(size), by_hand=bool(wanted and wanted != "auto") or (not wanted and by_hand(work))))
    return size, lines
