#!/usr/bin/env python3
"""Project 992 original sound synthesis (numpy only, deterministic). See Audio/API.md.

  python3 Audio/synth.py [--only ID ...] [--out DIR] [--jobs N]     (default out: cache/audio)

Writes 48 kHz 16-bit WAV files and Audio/manifest.json. `layers` is what the app loads and mixes today;
`extra_layers` has the same fields and is ignored by app versions that do not know it.
"""
import argparse, hashlib, multiprocessing, os, sys, time, wave
from snd_core import *
import snd_engine, snd_events, snd_miami, snd_movers, snd_places, snd_rail, snd_road

_ev = dict(snd_events.JOBS)
_eng = {l["id"]: (lambda l=l: snd_engine.layer(l)) for l in RECIPE["engine"]["layers"]}
_part = {l["id"] for l in RECIPE["engine"]["layers"] if l.get("kind")}
LAYERS = {k: v for k, v in _eng.items() if k not in _part}
LAYERS.update({
    "engine_startup": snd_engine.startup, "evt_heat_ticks": snd_engine.heat_ticks, "evt_train_pass": _ev.pop("evt_train_pass"),
    "road_dry": snd_road.road_dry, "road_wet": snd_road.road_wet, "wind": snd_road.wind,
    "rain_light": snd_road.rain("rain_light", -3, 110, 9, -34), "rain_heavy": snd_road.rain("rain_heavy", 3, 480, 16, -29),
    "amb_tunnel": snd_road.amb_tunnel, "ir_tunnel": snd_road.tunnel_ir("concrete"),
})
EXTRA = {k: v for k, v in _eng.items() if k in _part}
EXTRA.update({"engine_crackle_a": snd_engine.crackle("a", .7, 7), "engine_crackle_b": snd_engine.crackle("b", .9, 12),
              "engine_crackle_c": snd_engine.crackle("c", .5, 4), "engine_upshift": snd_engine.upshift})
EXTRA.update({"road_dry_slow": snd_road.road_dry_slow, "road_snow": snd_road.road_snow, "road_cobbles": snd_road.road_cobbles,
              "road_coarse": snd_road.road_coarse, "deck_joint_thump": snd_road.deck_joint, "rain_glass": snd_road.rain_glass,
              "rain_roof": snd_road.rain_roof, "rain_steel_drum": snd_road.rain_steel, "drip_sparse": snd_road.drip,
              "wiper_sweep": snd_road.wiper, "thunder_near": snd_road.thunder("thunder_near", 200, 6, -22),
              "thunder_far": snd_road.thunder("thunder_far", 4500, 7, -30),
              "thunder_mid": snd_road.thunder("thunder_mid", 1500, 9, -26), "thunder_mid_b": snd_road.thunder("thunder_mid_b", 2400, 10, -27),
              "thunder_roll": snd_road.thunder("thunder_roll", 8000, 12, -31)})
EXTRA.update({"ir_" + k: snd_road.tunnel_ir(k) for k in snd_road.LININGS if k != "concrete"})
EXTRA.update({"place_" + k: snd_places.bed(k) for k in snd_places.BEDS})
EXTRA.update(_ev)
EXTRA.update(snd_miami.JOBS)
EXTRA.update(snd_movers.JOBS)
EXTRA.update(snd_rail.JOBS)
# The three shared beds of the current app are the neutral place beds under their old names: no second file.
SHARED = {"amb_city": ("place_new-york", ["tokyo", "nocturne", "new-york", "miami", "dubai"]),
          "amb_nature": ("place_norway", ["norway", "iceland", "swiss-alps", "elysium"]),
          "amb_coast": ("place_amalfi", ["amalfi"])}
JOBS = {**LAYERS, **EXTRA}
# Heard from one spot (the car) or from high and far away: one channel is enough and halves the file.
MONO = {"road_dry", "road_wet", "road_dry_slow", "road_snow", "road_cobbles", "road_coarse", "rain_glass", "rain_roof",
        "helicopter_pass", "jet_pass", "thunder_near", "thunder_far", "thunder_mid", "thunder_mid_b", "thunder_roll", "train_horn"}


def write_wav(path, x, seed):
    """16-bit PCM with triangular dither: every file here is far louder than that noise floor."""
    r = np.random.default_rng(seed)
    v = np.rint(x.T * 32767 + r.random(x.T.shape) - r.random(x.T.shape))
    tmp = path.with_suffix(".part")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(x.shape[0]); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(np.clip(v, -32768, 32767).astype("<i2").tobytes())
    tmp.replace(path)


def recipe_of(name):
    """What a sound depends on: a build that was interrupted, or where one recipe changed, makes only the rest."""
    mod = JOBS[name].__module__ if JOBS[name].__module__.startswith("snd_") else "snd_engine"      # the engine's layers are made by a line of this file
    need = {"snd_core", mod} | {"snd_events": {"snd_engine"}, "snd_miami": {"snd_events", "snd_engine"}}.get(mod, set())
    return hashlib.sha256(b"".join((HERE / f"{m}.py").read_bytes() for m in sorted(need)) + (HERE / "recipe.json").read_bytes() + str(name in MONO).encode()).hexdigest()[:16]


def kept(name, out):
    """The entry of a finished file, if its recipe is still the same."""
    note = Path(out) / ".made" / f"{name}.json"
    if note.exists():
        q = json.loads(note.read_text()); wav = Path(out) / f"{name}.wav"
        if q["recipe"] == recipe_of(name) and wav.exists() and wav.stat().st_size == q["entry"]["bytes"]:
            return q["entry"]
    return None


def make(job):
    name, out = job
    t0 = time.time()
    if (e := kept(name, out)) is not None:
        return name, e, 0.0
    x, meta = JOBS[name]()
    x = np.atleast_2d(x)
    if name in MONO:
        want = db(x.std())
        x = level(x.mean(0)[None], want)
    if meta["loop"]:
        x = x - x.mean(1, keepdims=True)
    if not np.isfinite(x).all():
        raise RuntimeError(f"{name}: non-finite samples")
    pk = db(upsampled_peak(x))
    if pk > -2:
        raise RuntimeError(f"{name}: true peak {pk:.2f} dBTP exceeds -2")
    if name in EXTRA and meta["kind"] == "impulse_response":
        meta["kind"] = "impulse_response_variant"
    path = Path(out) / f"{name}.wav"
    write_wav(path, x, int(rng_for(name + "/dither").integers(2 ** 31)))
    n = x.shape[1]
    e = {"file": path.name, "status": "baked", **meta, "channels": int(x.shape[0]), "frames": n, "duration_s": round(n / SR, 6),
         "true_peak_dbtp": round(pk, 2), "rms_dbfs": round(db(np.sqrt(np.mean(x ** 2))), 2),
         "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    if meta["loop"]:
        e["loop_start_frame"], e["loop_end_frame"] = 0, n         # end is exclusive
        e["seam_step_ratio"] = round(float(np.abs(x[:, 0] - x[:, -1]).max() / np.abs(np.diff(x, axis=1)).max()), 3)
    note = Path(out) / ".made" / f"{name}.json"; note.parent.mkdir(exist_ok=True)
    note.with_suffix(".part").write_text(json.dumps(dict(recipe=recipe_of(name), entry=e))); note.with_suffix(".part").replace(note)
    return name, e, time.time() - t0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*", choices=list(JOBS))
    ap.add_argument("--out", type=Path, default=HERE.parent / "cache" / "audio")
    ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    t0, mpath = time.time(), HERE / "manifest.json"
    done = {}
    if a.only and mpath.exists():
        old = json.loads(mpath.read_text())
        done = {**old["layers"], **old.get("extra_layers", {})}
    todo = sorted(((k, str(a.out)) for k in (a.only or JOBS)), key=lambda j: not j[0].startswith(("place_", "evt_train")))
    pool = multiprocessing.Pool(a.jobs) if a.jobs > 1 and len(todo) > 1 else None
    try:
        for name, e, s in (pool.imap_unordered(make, todo) if pool else map(make, todo)):
            done[name] = e
            print(f"{name:20s} {e['duration_s']:6.2f}s  tp {e['true_peak_dbtp']:6.2f}  rms {e['rms_dbfs']:6.1f}  seam {e.get('seam_step_ratio', '-')}  {s:.1f}s", flush=True)
    finally:
        if pool:
            pool.terminate()
    for k, (src, places) in SHARED.items():
        if src in done:
            done[k] = {**done[src], "kind": "ambience", "places": places, "same_file_as": src}
            (a.out / f"{k}.wav").unlink(missing_ok=True)          # left over from version 1
    order = lambda names: {k: done[k] for k in names if k in done}
    man = {"schema": "p992.audio.manifest/1", "generator": RECIPE["generator"],
           "recipe_sha256": hashlib.sha256((HERE / "recipe.json").read_bytes()).hexdigest(), "sample_rate_hz": SR,
           "origin": "Original synthesis for Project 992. No recordings or third-party samples.",
           "engine_runtime": RECIPE["engine"]["runtime"],
           "layers": order([*LAYERS, *SHARED]), "extra_layers": order(EXTRA)}
    man["total_bytes"] = sum({v["file"]: v["bytes"] for v in done.values()}.values())
    mpath.write_text(json.dumps(man, indent=1) + "\n")
    print(f"{len(done)} layers, {man['total_bytes'] / 1e6:.1f} MB, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
