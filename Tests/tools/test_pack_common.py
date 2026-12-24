"""python3 Tests/tools/test_pack_common.py"""
import copy, json, os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "Tools"))
import pack_common as pc

COLOR = {"primaries": "bt709", "transfer": "iec61966-2-1", "matrix": "bt709", "fullRange": False}


def pack(folder):
    os.makedirs(os.path.join(folder, "media"))
    segments = []
    for name, kind, frames in (("loop.a", "loop", 1800), ("out", "departure", 360), ("in", "arrival", 360)):
        with open(os.path.join(folder, "media", name + ".mov"), "wb") as f:
            f.write(name.encode() * 50)
        segments.append({"id": name, "kind": kind, "recipe": "Locations/miami/scene.py", "seam": "main", "frameRate": {"num": 30, "den": 1},
                         "frameCount": frames, "media": pc.media_entry(folder, f"media/{name}.mov", codec="hevc", width=2560,
                                                                       height=1664, sourceWidth=1280, sourceHeight=832, color=COLOR)})
    m = {**pc.location_header("miami"), "segments": segments}
    pc.write_json(os.path.join(folder, "manifest.json"), m)
    return m


class Packs(unittest.TestCase):
    def test_verify(self):
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, "miami")
            m = pack(folder)
            self.assertEqual(pc.verify_pack(folder), m)
            path = os.path.join(folder, "media", "out.mov")
            data = open(path, "rb").read()
            open(path, "wb").write(b"X" + data[1:])
            with self.assertRaisesRegex(pc.PrepError, r"segments\[1\]\.media\.sha256"):
                pc.verify_pack(folder)
            open(path, "wb").write(data[1:])
            with self.assertRaisesRegex(pc.PrepError, "bytes"):
                pc.verify_pack(folder)

    def test_rules(self):
        with tempfile.TemporaryDirectory() as d:
            m = pack(os.path.join(d, "miami"))
        cases = [("schemaVersion", lambda x: x.update(schemaVersion=1)), ("startMinute", lambda x: x.update(startMinute=0)),
                 ("segments[1].frameCount", lambda x: x["segments"][1].update(frameCount=180)),
                 ("segments[0].media.path", lambda x: x["segments"][0]["media"].update(path="../x")),
                 ("segments[0].recipe", lambda x: x["segments"][0].update(recipe="/x")),
                 ("segments[0].media.color", lambda x: x["segments"][0]["media"].pop("color")),
                 ("segments[2].media.status", lambda x: x["segments"][2]["media"].update(status="missing")),
                 ("segments[0].weather", lambda x: x["segments"][0].update(weather=["fog"])),
                 ("fallbackSegmentID", lambda x: x.update(fallbackSegmentID="out"))]
        schema = None
        try:
            import jsonschema
            schema = jsonschema.Draft202012Validator(json.load(open(os.path.join(ROOT, "Shared/schema/manifest.schema.json"))))
            self.assertEqual([e.message for e in schema.iter_errors(m)], [])
        except ImportError:
            print("jsonschema is not installed: the JSON Schema file itself was not exercised")
        self.assertEqual(pc.validate_manifest(m), [])
        for field, change in cases:
            bad = copy.deepcopy(m)
            change(bad)
            self.assertEqual([f for f, _ in pc.validate_manifest(bad)], [field])
            if schema and field not in ("segments[1].frameCount", "fallbackSegmentID"):   # rules a schema cannot state
                self.assertTrue(list(schema.iter_errors(bad)), field)


class Events(unittest.TestCase):
    def test_events(self):
        schema = json.load(open(os.path.join(ROOT, "Shared", "schema", "manifest.schema.json")))
        try:
            import jsonschema
        except ImportError:
            jsonschema = None
        with tempfile.TemporaryDirectory() as d:
            m = pack(os.path.join(d, "miami"))
            m["segments"][0]["stops"] = [{"start": 1000, "end": 1200}]
            rate = {"num": 30, "den": 1}

            def event(frames, **e):
                return {"id": "x", "kind": "event", "recipe": "a.py", "frameRate": rate, "frameCount": frames, "media": {"status": "missing"},
                        "event": {"loop": "loop.a", **e}}
            rect = dict(x=0, y=200, width=400, height=300)
            branch, patch = dict(form="branch", exitFrame=600, rejoinFrame=960), dict(form="patch", f0=1700, f1=2000, rect=rect, feather=20)
            good = [event(360, **branch, kind="spirited", hours={"from": 22, "to": 5}, tags=["supercar"]), event(300, **patch, rarity="legendary", occasion="new-year")]
            bad = [event(360, **{**branch, "rejoinFrame": 1001}), event(360, **{**branch, "loop": "y"}), event(60, **branch), event(299, **patch),
                   event(300, **{**patch, "feather": 151}), event(300, **{**patch, "rect": {**rect, "x": 2200}})]
            shape = [event(360, form="branch", exitFrame=600), event(300, **{**patch, "kind": "spirited"}), event(300, **{**patch, "months": [13]}),
                     event(300, **{**patch, "chance": 0}), {**event(300, **patch), "event": None}]
            for s, fine, formal in [(x, True, True) for x in good] + [(x, False, True) for x in bad] + [(x, False, False) for x in shape]:
                doc = {**m, "segments": m["segments"] + [s]}
                self.assertEqual(not pc.validate_manifest(doc), fine, (s, pc.validate_manifest(doc)))
                if jsonschema:
                    self.assertEqual(jsonschema.Draft202012Validator(schema).is_valid(doc), formal, s)
            self.assertEqual(pc.event_covered(dict(form="branch", exitFrame=1700, rejoinFrame=200), 1800), 300)

    def test_sky_chains_secrets_and_sound(self):
        schema = json.load(open(os.path.join(ROOT, "Shared", "schema", "manifest.schema.json")))
        try:
            import jsonschema
        except ImportError:
            jsonschema = None
        with tempfile.TemporaryDirectory() as d:
            m = pack(os.path.join(d, "norway"))
            base = dict(form="patch", loop="loop.a", f0=100, f1=400, rect=dict(x=0, y=200, width=400, height=300), feather=20)

            def doc(event=None, gate=None, on=0):
                segments = [dict(x) for x in m["segments"]]
                if gate is not None:
                    segments[on]["gate"] = gate
                if event is not None:
                    segments.append({"id": "x", "kind": "event", "recipe": "a.py", "frameRate": {"num": 30, "den": 1}, "frameCount": 300,
                                     "media": {"status": "missing"}, "event": {**base, **event}})
                return {**m, "segments": segments}
            tunnel = next(i for i, x in enumerate(m["segments"]) if x["kind"] != "loop")
            cases = [
                (doc(dict(moon=["full"], seasons=["winter"], occasion="new-year-fireworks")), True, True),
                (doc(dict(occasion="solstice", unlocks="fireball", secret=True)), True, True),
                (doc(dict(requires="fireball", requiresWithin=24, sound=dict(name="evt_rumble", distance=3000, delay=2.5))), True, True),
                (doc(gate=dict(moon=["full", "waning-gibbous"], seasons=["summer"], occasion="holidays")), True, True),
                (doc(dict(moon=["blue"])), False, False),
                (doc(dict(seasons=["monsoon"])), False, False),
                (doc(dict(sound=dict(name="../x"))), False, False),
                (doc(dict(sound=dict(name="evt", distance=-1))), False, False),
                (doc(dict(sound=dict(name="evt", delay=61))), False, False),
                (doc(dict(sound=dict(distance=5))), False, False),
                (doc(dict(requires="a", unlocks="a")), False, True),
                (doc(dict(requires="a", requiresWithin=100)), False, False),
                (doc(dict(unlocks="")), False, False),
                (doc(dict(secret="yes")), False, False),
                (doc(gate=dict(moon=["half"])), False, False),
                (doc(gate=dict(occasion="easter")), False, False),
                (doc(gate=dict(moon=["full"]), on=tunnel), False, True),
            ]
            for document, fine, formal in cases:
                self.assertEqual(not pc.validate_manifest(document), fine, (document["segments"][-1], pc.validate_manifest(document)))
                if jsonschema:
                    self.assertEqual(jsonschema.Draft202012Validator(schema).is_valid(document), formal, document["segments"][-1])
            self.assertEqual(pc.CHAIN_HOURS, 36)
            self.assertEqual(len(pc.MOON_PHASES), 8)


unittest.main()
