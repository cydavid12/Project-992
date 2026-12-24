"""Amalfi: a 60 s lap of a limestone cliff road above the sea. See Tools/SCENE_API.md; the numbers are in layout.py."""
import math, os, sys

SCENE = {"api": 1, "weather": ["haze"], "light": ["day"], "samples": 64, "threshold": 0.02, "interpolate": True,
         "movers_note": "ferry, scooters, van and the oncoming bus"}
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
WHEN, NORTH = "2026-09-18T11:05", 35.0
FRAMES, FPS = 1800, 30


def _paths():
    for p in (HERE, ROOT + "/World", ROOT + "/Vehicle", ROOT + "/Motion", ROOT + "/Effects"):
        if p not in sys.path:
            sys.path.append(p)


def prepare(track_dir):
    _paths(); import layout
    layout.main(track_dir)


def build(clip, track_dir, quality, only=None):
    """only: set of part names for quick looks (land sea road car village green life)."""
    _paths(); import place
    return place.Amalfi(clip, track_dir, quality, only)
