"""Miami metres: transverse Mercator at the district origin, the same frame as World/geo_fetch.Frame.

pyproj is not required. Godot is (east, up, -north).
"""
import math

import numpy as np

LAT0 = 25.776693
LON0 = -80.161792
A = 6378137.0
F = 1.0 / 298.257223563
E2 = F * (2.0 - F)
EP2 = E2 / (1.0 - E2)
_E1 = (1.0 - math.sqrt(1.0 - E2)) / (1.0 + math.sqrt(1.0 - E2))
_LAT0 = math.radians(LAT0)
_LON0 = math.radians(LON0)


def _M(lat):
    e2 = E2
    return A * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * lat
                - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * np.sin(2 * lat)
                + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * np.sin(4 * lat)
                - (35 * e2 ** 3 / 3072) * np.sin(6 * lat))


_M0 = float(_M(_LAT0))


def en(lon, lat):
    """Longitude/latitude degrees -> east, north metres."""
    lat = np.radians(np.asarray(lat, float))
    lon = np.radians(np.asarray(lon, float))
    N = A / np.sqrt(1 - E2 * np.sin(lat) ** 2)
    T = np.tan(lat) ** 2
    C = EP2 * np.cos(lat) ** 2
    AA = (lon - _LON0) * np.cos(lat)
    x = N * (AA + (1 - T + C) * AA ** 3 / 6 + (5 - 18 * T + T * T + 72 * C - 58 * EP2) * AA ** 5 / 120)
    y = (_M(lat) - _M0 + N * np.tan(lat) * (AA ** 2 / 2 + (5 - T + 9 * C + 4 * C * C) * AA ** 4 / 24
                                            + (61 - 58 * T + T * T + 600 * C - 330 * EP2) * AA ** 6 / 720))
    return np.stack([x, y], -1)


def ll(east, north):
    """East, north metres -> longitude, latitude degrees. Inverse of en()."""
    east = np.asarray(east, float)
    north = np.asarray(north, float)
    mu = (_M0 + north) / (A * (1 - E2 / 4 - 3 * E2 ** 2 / 64 - 5 * E2 ** 3 / 256))
    e1 = _E1
    lat1 = mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * np.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * np.sin(4 * mu) + (151 * e1 ** 3 / 96) * np.sin(6 * mu)
    N1 = A / np.sqrt(1 - E2 * np.sin(lat1) ** 2)
    T1 = np.tan(lat1) ** 2
    C1 = EP2 * np.cos(lat1) ** 2
    R1 = A * (1 - E2) / (1 - E2 * np.sin(lat1) ** 2) ** 1.5
    D = east / N1
    lat = lat1 - (N1 * np.tan(lat1) / R1) * (D ** 2 / 2 - (5 + 3 * T1 + 10 * C1 - 4 * C1 * C1 - 9 * EP2) * D ** 4 / 24
                                             + (61 + 90 * T1 + 298 * C1 + 45 * T1 * T1 - 252 * EP2 - 3 * C1 * C1) * D ** 6 / 720)
    lon = _LON0 + (D - (1 + 2 * T1 + C1) * D ** 3 / 6 + (5 - 2 * C1 + 28 * T1 - 3 * C1 * C1 + 8 * EP2 + 24 * T1 * T1) * D ** 5 / 120) / np.cos(lat1)
    return np.degrees(lon), np.degrees(lat)


def godot(east, north, up):
    """Engine axes: x east, y up, z south."""
    return np.stack([np.asarray(east, float), np.asarray(up, float), -np.asarray(north, float)], -1)
