"""HEVC Main10 encoding and checking. The Mac uses Apple's encoder through pack_encode_mac.swift, Linux (tests) uses FFmpeg.

Both receive the same thing: finished 10-bit pictures (P010, BT.709 matrix, video range) on standard input. The colour conversion is
done here, once, so it is identical on both. Values come from Effects/settings.json.
"""
import json
import os
import shutil
import struct
import subprocess
import sys

import numpy as np

from pack_common import PROJECT, PrepError, fsync_path, read_json

SETTINGS = os.path.join(PROJECT, "Effects", "settings.json")
MAC_SOURCE = os.path.join(PROJECT, "Tools", "pack_encode_mac.swift")
DITHER = read_json(SETTINGS)["encode"].get("dither_levels", 1)
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def settings():
    s = read_json(SETTINGS)
    e, c = s["encode"], s["colour"]
    if c["display"] == "sRGB" and e["transfer"] != "iec61966-2-1":
        raise PrepError("Effects/settings.json renders sRGB pixels but would tag them as " + e["transfer"])
    if (e["codec"], e["profile"], e["range"]) != ("hevc", "main10", "tv") or e["matrix"] != "bt709" or e["primaries"] != "bt709":
        raise PrepError("this encoder supports SDR HEVC Main10, BT.709 primaries and matrix, video range")
    if e["maxrate_mbps"] < e["bitrate_mbps"] or e["gop_frames"] < 1 or e["dither_levels"] < 1:
        raise PrepError("invalid bitrate or key-frame values in Effects/settings.json")
    return s


def sized(s, width, height):
    """The settings with the bit rate for this picture: the figures in the file are for render.width x render.height, the rest follows by area."""
    k = max(width * height / (s["render"]["width"] * s["render"]["height"]), .06)
    return dict(s, encode=rates(s["encode"], k))


def rates(e, k):
    return dict(e, **{n: round(e[n] * k, 2) for n in ("bitrate_mbps", "maxrate_mbps", "bufsize_mbit")})


def colour_tags(s):
    e = s["encode"]
    return {"primaries": e["primaries"], "transfer": e["transfer"], "matrix": e["matrix"], "fullRange": False}


def check_png(path, width, height):
    """True for a complete PNG of the expected size with 16 bits per channel, RGB."""
    try:
        with open(path, "rb") as f:
            head = f.read(33)
            f.seek(-12, os.SEEK_END)
            tail = f.read(12)
    except OSError:
        return False
    if len(head) < 33 or head[:8] != PNG_MAGIC or tail[4:8] != b"IEND":
        return False
    return struct.unpack(">IIBB", head[16:26]) == (width, height, 16, 2)


def p010(rgb, seed, dither=None):
    """float32 RGB 0..1 (sRGB coded) to P010 bytes. Fine noise replaces banding in skies and tunnels: triangular, `dither` levels of 1023
    to either side (settings: encode.dither_levels), 1 at least, because less leaves steps of its own. Its mean is zero."""
    h, w, _ = rgb.shape
    if h % 2 or w % 2:
        raise PrepError("width and height must be even")
    rng = np.random.default_rng(seed)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    y = .2126 * r + .7152 * g + .0722 * b
    k = DITHER if dither is None else dither
    noise = lambda shape: .5 + k * (rng.random(shape, np.float32) - rng.random(shape, np.float32))
    luma = 64 + 876 * y + noise(y.shape)
    out = [np.clip(luma, 64, 940).astype(np.uint16) << 6]
    cbcr = np.empty((h // 2, w // 2, 2), np.uint16)
    for n, c in enumerate(((b - y) / 1.8556, (r - y) / 1.5748)):
        c = (c[::2] + c[1::2]) / 2                        # HEVC chroma sits on the left column, halfway between two rows
        left, right = c[:, np.maximum(np.arange(0, w, 2) - 1, 0)], c[:, 1::2]
        cbcr[..., n] = np.clip(512 + 896 * (left + 2 * c[:, ::2] + right) / 4 + noise((h // 2, w // 2)), 64, 960).astype(np.uint16) << 6
    return out[0].tobytes() + cbcr.tobytes()


def luma(rgb):
    """Exact luma in 10-bit code values, without dither, for comparing."""
    return 64 + 876 * (.2126 * rgb[..., 0] + .7152 * rgb[..., 1] + .0722 * rgb[..., 2])


def depth_size(width, height):
    """A quarter of the picture; the picture itself in tiny tests, because encoders need at least 64 pixels."""
    w, h = width // 8 * 2, height // 8 * 2
    return (w, h) if min(w, h) >= 64 else (width, height)


def depth_p010(z, width, height):
    """Metres from the camera to a grey 10-bit picture, 0 to 100 m from black to white (Compositor.metal, metresAt). The nearest point of each square counts,
    so that an outline moves with the car and not with the road behind it."""
    for ax, n in ((0, height), (1, width)):
        z = np.minimum.reduceat(z, np.arange(n) * z.shape[ax] // n, ax)
    luma = np.round(64 + 876 * np.clip(np.nan_to_num(z, nan=1e9, posinf=1e9) / 100, 0, 1)).astype(np.uint16) << 6
    return luma.tobytes() + np.full((height // 2, width), 512 << 6, np.uint16).tobytes()


# ---------- tools ----------
def find_tools(cache, build=True):
    """What encodes and checks on this machine: ("apple", helper) or ("ffmpeg", ffmpeg, ffprobe). Installs nothing."""
    if sys.platform == "darwin":
        tool = os.path.join(cache, "p992-hevc")
        if not os.path.exists(tool) or os.path.getmtime(tool) < os.path.getmtime(MAC_SOURCE):
            if not build:
                raise PrepError("the encoder helper is not built yet; run Tools/setup-mac.sh")
            os.makedirs(cache, exist_ok=True)
            r = subprocess.run(["xcrun", "swiftc", "-O", MAC_SOURCE, "-o", tool + ".new"], capture_output=True, text=True)
            if r.returncode:
                raise PrepError("the encoder helper does not compile:\n" + r.stderr[-1500:])
            os.replace(tool + ".new", tool)
        return ("apple", tool)
    ff, probe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ff or not probe:
        raise PrepError("FFmpeg and ffprobe were not found. Nothing was installed.")
    return ("ffmpeg", ff, probe)


def decode(tools, path, first, count, width, height):
    """Yields `count` pictures from number `first` on, as (luma, chroma) 10-bit code values."""
    if tools[0] == "apple":
        cmd = [tools[1], "decode", path, str(first), str(count)]
    else:
        cmd = [tools[1], "-hide_banner", "-nostdin", "-v", "error", "-i", path, "-vf", f"select=between(n\\,{first}\\,{first + count - 1})", "-fps_mode", "passthrough",
               "-frames:v", str(count), "-pix_fmt", "p010le", "-f", "rawvideo", "-"]
    size, p = width * height * 3, subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for n in range(count):
            data = p.stdout.read(size)
            if len(data) != size:
                p.kill()
                raise PrepError(f"{os.path.basename(path)}: picture {first + n} cannot be read: {p.stderr.read().decode(errors='replace').strip()[:300]}")
            yield split(data, width, height)
    finally:
        if p.poll() is None:
            p.kill()
        p.communicate()


def split(data, width, height):
    """P010 bytes to (luma, chroma) code values."""
    a = np.frombuffer(data, "<u2") >> 6
    return a[:width * height].reshape(height, width), a[width * height:].reshape(height // 2, width // 2, 2)


class Encoder:
    """One encoder process. Write pictures in order, then finish()."""

    def __init__(self, tools, s, fps, width, height, out, log):
        e, self.out, self.count, self.log = s["encode"], out, 0, log
        gop = str(e["gop_frames"])
        if tools[0] == "apple":
            cmd = [tools[1], "encode", out, str(width), str(height), str(fps), str(e["bitrate_mbps"]), str(e["maxrate_mbps"]), gop]
        else:
            tags = ["-color_primaries", e["primaries"], "-color_trc", e["transfer"], "-colorspace", e["matrix"], "-color_range", "tv"]
            cmd = [tools[1], "-hide_banner", "-nostdin", "-loglevel", "warning", "-y", "-f", "rawvideo", "-pix_fmt", "p010le", *tags,
                   "-s", f"{width}x{height}", "-framerate", str(fps), "-i", "pipe:0", "-an", "-pix_fmt", "yuv420p10le", "-c:v", "libx265",
                   "-profile:v", "main10", "-preset", "medium", "-b:v", f"{e['bitrate_mbps']}M", "-maxrate", f"{e['maxrate_mbps']}M",
                   "-bufsize", f"{e['bufsize_mbit']}M", "-x265-params",
                   f"keyint={gop}:min-keyint={gop}:scenecut=0:open-gop=0:bframes=0:repeat-headers=0:log-level=error",
                   *tags, "-tag:v", "hvc1", "-video_track_timescale", str(fps * 1000), "-movflags", "+faststart", "-f", "mp4", out]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=log, stderr=log)

    def write(self, picture):
        try:
            self.p.stdin.write(picture)
        except BrokenPipeError:
            self.p.wait()
            raise PrepError(f"the encoder stopped early; see {self.log.name}") from None
        self.count += 1

    def finish(self):
        self.p.stdin.close()
        if self.p.wait() != 0:
            raise PrepError(f"the encoder failed; see {self.log.name}")
        fsync_path(self.out)

    def abort(self):
        """Stops only this process. Its output has a temporary name and is written again next time."""
        if self.p.poll() is None:
            self.p.kill()
        self.p.wait()


def join(tools, parts, out, fps, log):
    """Puts finished pieces of one film behind each other without encoding them again. Each piece begins with a key frame."""
    if tools[0] == "apple":
        cmd = [tools[1], "join", out, str(fps), *parts]
    else:
        names = out + ".txt"
        with open(names, "w") as f:
            f.writelines("file '" + p.replace("'", "'\\''") + "'\n" for p in parts)
        cmd = [tools[1], "-hide_banner", "-nostdin", "-loglevel", "warning", "-y", "-f", "concat", "-safe", "0", "-i", names, "-c", "copy", "-tag:v", "hvc1",
               "-video_track_timescale", str(fps * 1000), "-movflags", "+faststart", "-f", "mp4", out]
    rc = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log).returncode
    if tools[0] != "apple":
        os.remove(names)
    if rc:
        raise PrepError(f"joining the pieces failed; see {log.name}")
    fsync_path(out)


def _inspect(tools, path):
    """The same facts from either tool; decodes every picture."""
    if tools[0] == "apple":
        r = subprocess.run([tools[1], "check", path], capture_output=True, text=True)
        if r.returncode:
            raise PrepError(f"{os.path.basename(path)} does not decode: {r.stderr.strip()[:300]}")
        return json.loads(r.stdout)
    r = subprocess.run([tools[2], "-v", "error", "-select_streams", "v:0", "-show_streams", "-show_entries", "packet=pts,flags",
                        "-of", "json", path], capture_output=True, text=True)
    if r.returncode or r.stderr.strip():
        raise PrepError(f"unreadable video {os.path.basename(path)}: {r.stderr.strip()[:300]}")
    d = json.loads(r.stdout)
    v, packets = d["streams"][0], d["packets"]
    r = subprocess.run([tools[1], "-hide_banner", "-nostdin", "-v", "error", "-xerror", "-i", path, "-f", "null", "-"], capture_output=True, text=True)
    if r.returncode or r.stderr.strip():
        raise PrepError(f"{os.path.basename(path)} does not decode cleanly: {r.stderr.strip()[:300]}")
    num, den = map(int, v["time_base"].split("/"))
    return dict(codec=v["codec_tag_string"], tenBit="10" in v.get("pix_fmt", ""), width=v["width"], height=v["height"], primaries=v.get("color_primaries"),
                transfer=v.get("color_transfer"), matrix=v.get("color_space"), fullRange=v.get("color_range") != "tv", frames=len(packets),
                times=[int(p["pts"]) * num / den for p in packets], keys=[i for i, p in enumerate(packets) if p["flags"].startswith("K")])


def verify(tools, path, s, fps, frames, width, height):
    """Raise unless the file is exactly what the manifest will say it is."""
    d, gop = _inspect(tools, path), s["encode"]["gop_frames"]
    want = dict(codec="hvc1", tenBit=True, width=width, height=height, frames=frames, **colour_tags(s))
    bad = [f"{k} is {d.get(k)!r}, expected {v!r}" for k, v in want.items() if d.get(k) != v]
    if any(abs(t - i / fps) > 1e-4 for i, t in enumerate(d["times"])):
        bad.append("frame times are not constant or do not start at zero")
    keys = d["keys"]
    if not keys or keys[0] != 0 or any(b - a > gop for a, b in zip(keys, keys[1:] + [frames])):
        bad.append(f"key frames are more than {gop} frames apart")
    if bad:
        raise PrepError(f"{os.path.basename(path)}: " + "; ".join(bad))
