"""Miami's own houses for Runtime/worldgen/wg_buildings.py: South Beach, km 0 to 3.5 (beach.py), and Midtown and Wynwood, km 14 to 21 (wynwood.py).

This file only shares out the hooks. Both parts are loaded once, when somebody first asks for a rule; the city is pickled, so a style must stay plain numbers and words.
"""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
STYLES, _part = {}, {}


def part(name):
    if name not in _part:
        s = importlib.util.spec_from_file_location("p992_" + name, os.path.join(HERE, name + ".py"))
        _part[name] = m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
        STYLES.update(m.STYLES)
    return _part[name]


def beach():
    return part("beach")


def wynwood():
    return part("wynwood")


def classify(city, h):
    return beach().classify(city, h) or wynwood().classify(city, h)


def faces(city, h, w):
    beach().faces(city, h, w)


def finish(city, h):
    beach().finish(city, h)
    wynwood().finish(city, h)


def facade(city, m, h, w, lod, top, foot, seed):
    return wynwood().facade(city, m, h, w, lod, top, foot, seed)


def dress(city, m, h, w, rows, lod, rk, wc, top):
    beach().dress(city, m, h, w, rows, lod, rk, wc, top)


def roof(city, m, h, deck, lod):
    beach().roof(city, m, h, deck, lod)


def built(city, m, h, lod):
    wynwood().built(city, m, h, lod)


def tile(city, m, i, j, lod):
    wynwood().tile(city, m, i, j, lod)


def props(G, K, PR):
    wynwood().props(G, K, PR)
