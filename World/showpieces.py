"""Showpieces: big rare moments. Usage: showpieces.add("robot_statue", scene, camera, at=(x, y, z), heading=h, t0=5.).pose(frame). See SHOWPIECES_API.md."""
import importlib

EVENTS = {"robot_statue": ("city", "RobotStatue"), "neon_wave": ("city", "NeonWave"), "drift_meet": ("city", "DriftMeet"), "signal_light": ("city", "SignalLight"), "elevated_sparks": ("city", "ElevatedSparks"), "villain_chase": ("city", "VillainChase"), "steam_burst": ("city", "SteamBurst"), "clock_strike": ("city", "ClockStrike")}


def event(name):
    m, c = EVENTS[name]; return getattr(importlib.import_module("showpieces_" + m), c)


def add(name, scene, camera, **k):
    """Build one event. Returns an object with pose(frame), T, space, view, rest."""
    return event(name)(scene, camera, **k)

EVENTS.update({"fountain_show": ("wild", "FountainShow"), "sandstorm_wall": ("wild", "SandstormWall"), "camels": ("wild", "Camels"), "reindeer": ("wild", "Reindeer"), "lava_fissure": ("wild", "LavaFissure"), "geyser_burst": ("wild", "GeyserBurst"), "calving_glacier": ("wild", "CalvingGlacier"), "ice_cave": ("wild", "IceCave")})

EVENTS.update({"hotel_wave": ("dream", "HotelWave"), "heat_lightning": ("dream", "HeatLightning"), "boat_aground": ("dream", "BoatAground"), "powder_slide": ("dream", "PowderSlide"), "alpenglow_surge": ("dream", "AlpenglowSurge"), "bobsleigh_run": ("dream", "BobsleighRun"), "ice_hotel_glow": ("dream", "IceHotelGlow"), "rising_fall": ("dream", "RisingFall"), "floating_temple": ("dream", "FloatingTemple"), "forest_pulse": ("dream", "ForestPulse"), "second_moon": ("dream", "SecondMoon")})
