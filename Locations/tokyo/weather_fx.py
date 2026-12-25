"""Tokyo weather: turns the signature track or a plain state into rain, wet road, beads, spray, exhaust and haze.

    fx = weather_fx.Weather.from_signature("signature_light_rain", quality="final")
    fx.setup(car_objects, set_objects, camera, body=P992_Body)      # once, car at any pose
    fx.update(frame)                                               # after scene.frame_set(frame), every rendered frame
"""
import functools, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for p in (HERE, os.path.join(ROOT, "Effects"), os.path.join(ROOT, "Vehicle")):
    if p not in sys.path:
        sys.path.append(p)

import bpy
import state as fxs, surface, rain, spray, exhaust, beads, streams, ripples, splash, wet_road, fog, render_settings

# rail bridge deck, tunnel portal onward (x0, x1, y0, y1)
SHELTER = ((-8.0, 12.0, 36.0, 45.0), (-12.0, 16.0, 60.0, 600.0))
# small or enclosed parts that never shelter anything; leaving them out keeps the ray-cast trees under a gigabyte
NO_SHELTER = ("TK_Cables", "TK_exterior", "TK_w_", "TK_fw_", "TK_potted", "TK_archshop", "TK_security", "TK_plastic", "TK_cardboard", "TK_Bike", "TK_shop")
CABIN = ("P992_Wheels", "P992_Seat", "P992_Driver", "P992_Dash", "P992_Cage", "P992_Helmet", "P992_Glove", "P992_Wheel_", "P992_Harness", "P992_Console", "P992_Door", "P992_Boot")
CONDITIONS = {   # location weather ids; the four signature variants override these from signature.json
    "light_rain": dict(wetness=.85, precip=2.0, wind=(-1.2, .6), fog=.18),
    "heavy_rain": dict(wetness=1.0, precip=12.0, wind=(-2.5, 1.0), fog=.34),
    "recently_wet": dict(wetness=.6, precip=0.0, wind=(-.8, .3), fog=.14),
    "dry_clear": dict(wetness=0.0, precip=0.0, wind=(-.5, .2), fog=.05),
}
AIR_TEMP = 11.0      # late-autumn night: a faint vapour at idle, none under way


def tail_beads(geo, body):
    """Spend the drops of Effects/car_weather on what the chase camera sees. From there a 2560 px picture resolves 2.7 mm:
    merged drops of steady heavy rain, none that it cannot show. Call before CarWeather() is made."""
    beads.DMIN, beads.DMAX, beads.PER_M2, beads.CAP = 2.6, 9., dict(beads.PER_M2, final=16000), dict(beads.CAP, final=90000)
    o = body.matrix_world.translation
    box = ((o.x - 1.2, o.y - 1.3, o.z + .38), (o.x + 1.2, o.y + 1.35, o.z + 1.6))
    make = getattr(geo.Beads, "func", geo.Beads)
    geo.Beads = functools.partial(make, region=box)


def signature():
    with open(os.path.join(HERE, "signature.json")) as f:
        s = json.load(f)
    s["_c"] = {c: i for i, c in enumerate(s["columns"])}
    return s


class Weather:
    def __init__(self, state, quality="draft", track=None):
        self.state, self.quality, self.track = state, quality, track
        self.shelter = self.streams = self.body = None

    @classmethod
    def from_condition(cls, weather, quality="draft", **kw):
        return cls(fxs.FXState(air_temp=AIR_TEMP, humidity=.92, **{**CONDITIONS[weather], **kw}), quality)

    @classmethod
    def from_signature(cls, variant="signature_light_rain", quality="draft", **kw):
        s = signature(); c = s["_c"]
        v = next(x for x in s["variants"] if x["id"] == variant)
        base = dict(CONDITIONS[v["weather"]], wetness=v["road_wetness"], precip=v["precip_mm_h"], wind=tuple(v["wind_mps"]))
        st = fxs.FXState(air_temp=AIR_TEMP, humidity=.92, seed=s["selection"]["seed"], track_start=s["blender_start_frame"],
                         speed_track=tuple(r[c["speed_mps"]] for r in s["frames"]), **{**base, **kw})
        return cls(st, quality, s)

    def row(self, frame, column, default=None):
        if not self.track:
            return default
        i = min(max(frame - self.state.track_start, 0), len(self.track["frames"]) - 1)
        return self.track["frames"][i][self.track["_c"][column]]

    # ----------------------------------------------------------------------------------------------------------------
    def setup(self, car_objects, set_objects, camera, body=None, region=None):
        """region: world box of the car the camera can see at setup; spends beads there. Default: the rear and the top."""
        st, sc = self.state, bpy.context.scene
        self.cam, self.body = camera, body
        render_settings.apply(sc, self.quality)
        self.wet_materials, self.unwettable = wet_road.apply_all(SHELTER)
        car_objects = [o for o in car_objects if not o.name.startswith(CABIN)]
        roofs = [o for o in set_objects if o.type == "MESH" and not o.get("p992_no_shelter")]
        if st.precip > 0 and (roofs or car_objects):
            self.shelter = surface.shelter_bvh([o for o in roofs if not o.name.startswith(NO_SHELTER) and "exterior_aircon" not in o.data.name] + list(car_objects))
        if st.wetness >= .1 and car_objects:
            s = surface.Surface(car_objects)
            top = max(st.speed_track) if st.speed_track else st.speed
            self.beads = beads.build(st, s, body, self.quality, design_speed=top, region=region)
            self.streams = streams.Streams(st, s, body, region=region, design_speed=top * .5)
            try:
                import materials                        # paint film and sub-half-millimetre water belong to the paint shader
                materials.set_residue(wetness=.35 * st.wetness)
            except (ImportError, KeyError):
                pass
        import lighting
        fog.install(sc, lighting.HAZE)
        return self

    def road_film(self, y):
        """Tyres carry water into the tunnel; it runs out over the tiled section and the dark section is dry."""
        return 1.0 - fxs.smooth(62.0, 110.0, y)

    def update(self, frame):
        st = self.state
        y = self.row(frame, "car_y_m", self.body.matrix_world.translation.y if self.body else 0.0)
        local = st.with_(throttle=self.row(frame, "throttle", st.throttle) or 0.0)
        wet_road.set_state(local, frame)
        ripples.update(local, frame, self.quality)
        kw = {}
        if self.shelter is not None:
            kw["shelter"] = self.shelter
        rain.update_all(local, frame, self.cam, **kw)
        if self.shelter is not None and st.precip > 0 and self.quality == "final":
            c = self.cam.matrix_world.translation.y
            splash.update(local, frame, self.shelter, ((-5., 6.5, c + .8, c + 9., 6., .5), (-1.05, 1.05, y - 1.1, y + 3.5, 6., .15), (-6., 9., c + 9., c + 26., 6., .35)))
        spray.update(local.with_(wetness=st.wetness * self.road_film(y)), frame, self.body)
        exhaust.update(local, frame, self.body)
        if self.streams:
            self.streams.update(local, frame)
        fog.update(bpy.context.scene, local, self.cam)
        return local
