"""HEVC Main10 encoding and verification with FFmpeg.

Frames are piped to the encoder as they are rendered. Each part starts with an independently decodable frame, has a key
frame at least once a second and contains no reordered frames, so finished parts join without re-encoding.
Values come from Effects/settings.json; nothing about the picture is decided here.
"""
import json
import os
import shutil
import struct
import subprocess
import sys

from pack_common import PROJECT, PrepError, read_json

SETTINGS = os.path.join(PROJECT, "Effects", "settings.json")
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def settings():
    s = read_json(SETTINGS)
    e, c = s["encode"], s["colour"]
    if c["display"] == "sRGB" and e["transfer"] != "iec61966-2-1":
        raise PrepError("Effects/settings.json renders sRGB-encoded pixels but would tag them as "
                        f"{e['transfer']}; encode.transfer must be iec61966-2-1")
    if (e["codec"], e["profile"], e["range"]) != ("hevc", "main10", "tv") or e["matrix"] != "bt709" or e["primaries"] != "bt709":
        raise PrepError("this encoder supports SDR HEVC Main10, BT.709 primaries and matrix, video range")
    if e["maxrate_mbps"] < e["bitrate_mbps"] or e["gop_frames"] < 1:
        raise PrepError("invalid bitrate or key-frame values in Effects/settings.json")
    return s


def colour_tags(s):
    e = s["encode"]
    return {"primaries": e["primaries"], "transfer": e["transfer"], "matrix": e["matrix"], "fullRange": False}


def find_tools():
    """Locate FFmpeg without installing anything. P992_FFMPEG may name the binary; ffprobe must sit beside it or on PATH."""
    ff = os.environ.get("P992_FFMPEG") or shutil.which("ffmpeg")
    if not ff:
        for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
            if os.access(p, os.X_OK):
                ff = p
                break
    if not ff or not os.access(ff, os.X_OK):
        raise PrepError("FFmpeg was not found. Install it yourself, or set P992_FFMPEG to its path. Nothing was installed.")
    beside = os.path.join(os.path.dirname(ff), "ffprobe")
    probe = beside if os.access(beside, os.X_OK) else shutil.which("ffprobe")
    if not probe:
        raise PrepError("ffprobe was not found beside FFmpeg or on PATH.")
    return ff, probe


def pick_encoder(ff, s):
    """Hardware VideoToolbox on macOS, libx265 elsewhere. There is no silent fallback between them."""
    name = s["encode"]["encoder_mac" if sys.platform == "darwin" else "encoder_software"]
    out = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    if not any(line.split()[1:2] == [name] for line in out.splitlines()):
        raise PrepError(f"this FFmpeg has no {name} encoder")
    return name


def encoder_args(name, s):
    e = s["encode"]
    gop = e["gop_frames"]
    tags = ["-color_primaries", e["primaries"], "-color_trc", e["transfer"], "-colorspace", e["matrix"],
            "-color_range", e["range"]]
    # RGB input is full range. The matrix must be named, FFmpeg would otherwise use BT.601.
    vf = (f"scale=in_range=pc:out_range=tv:out_color_matrix={e['matrix']}:flags=lanczos+accurate_rnd+full_chroma_int"
          f"+full_chroma_inp,format={'p010le' if name == 'hevc_videotoolbox' else 'yuv420p10le'},"
          f"setparams=range=tv:color_primaries={e['primaries']}:color_trc={e['transfer']}:colorspace={e['matrix']}")
    rate = ["-b:v", f"{e['bitrate_mbps']}M", "-maxrate", f"{e['maxrate_mbps']}M", "-bufsize", f"{e['bufsize_mbit']}M"]
    a = ["-vf", vf, "-c:v", name, "-profile:v", e["profile"], "-g", str(gop), "-bf", "0", *rate, *tags]
    if name == "libx265":
        a += ["-preset", "medium", "-x265-params",
              f"keyint={gop}:min-keyint={gop}:scenecut=0:open-gop=0:bframes=0:repeat-headers=0:log-level=error"]
    else:
        a += ["-allow_sw", "0", "-realtime", "0"]
    return a + ["-tag:v", "hvc1"]


def timescale(rate):
    return str(rate["num"] * 1000 if rate["den"] == 1 else rate["num"])


class PartEncoder:
    """One FFmpeg process fed with complete PNG files."""

    def __init__(self, ff, name, s, rate, out, log, pass_fds=()):
        self.out, self.count = out, 0
        cmd = [ff, "-hide_banner", "-nostdin", "-loglevel", "warning", "-y", "-f", "image2pipe", "-c:v", "png",
               "-framerate", f"{rate['num']}/{rate['den']}", "-i", "pipe:0", "-an", *encoder_args(name, s),
               "-video_track_timescale", timescale(rate), "-f", "mp4", out]
        self.log = log
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=log, stderr=log, start_new_session=True,
                                  pass_fds=pass_fds)

    def feed(self, path):
        try:
            with open(path, "rb") as f:
                shutil.copyfileobj(f, self.p.stdin, 1 << 20)
        except BrokenPipeError:
            self.p.wait()
            raise PrepError(f"the encoder stopped early; see {self.log.name}") from None
        self.count += 1

    def finish(self):
        self.p.stdin.close()
        if self.p.wait() != 0:
            raise PrepError(f"the encoder failed; see {self.log.name}")

    def abort(self):
        """Stop only this process. Its output has a temporary name and is discarded."""
        if self.p.poll() is None:
            self.p.kill()
        self.p.wait()
        try:
            self.p.stdin.close()
        except OSError:
            pass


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
    w, h, depth, kind = struct.unpack(">IIBB", head[16:26])
    return (w, h, depth, kind) == (width, height, 16, 2)


def verify(probe, path, s, rate, frames, width, height):
    """Raise unless the file is exactly what the manifest will say it is."""
    r = subprocess.run([probe, "-v", "error", "-select_streams", "v:0", "-show_streams", "-show_entries",
                        "packet=pts,duration,flags", "-of", "json", path], capture_output=True, text=True)
    if r.returncode or r.stderr.strip():
        raise PrepError(f"unreadable video {os.path.basename(path)}: {r.stderr.strip()[:300]}")
    d = json.loads(r.stdout)
    if len(d.get("streams", [])) != 1:
        raise PrepError(f"{os.path.basename(path)} has no video stream")
    v, packets, e = d["streams"][0], d["packets"], s["encode"]
    want = {"codec_name": "hevc", "codec_tag_string": "hvc1", "width": width, "height": height,
            "color_primaries": e["primaries"], "color_transfer": e["transfer"], "color_space": e["matrix"],
            "color_range": "tv", "profile": "Main 10"}
    bad = [f"{k} is {v.get(k)!r}, expected {x!r}" for k, x in want.items() if v.get(k) != x]
    if "10" not in str(v.get("pix_fmt")):
        bad.append(f"pixel format is {v.get('pix_fmt')}")
    if len(packets) != frames:
        bad.append(f"{len(packets)} frames, expected {frames}")
    num, den = (int(x) for x in v["time_base"].split("/"))
    pts = [int(p["pts"]) for p in packets]
    # One frame lasts rate.den / rate.num seconds. Integer arithmetic keeps the check exact.
    if any(q * num * rate["num"] != i * den * rate["den"] for i, q in enumerate(pts)):
        bad.append("frame times are not constant or do not start at zero")
    keys = [i for i, p in enumerate(packets) if p["flags"].startswith("K")]
    gop = e["gop_frames"]
    if not keys or keys[0] != 0 or any(b - a > gop for a, b in zip(keys, keys[1:] + [frames])):
        bad.append(f"key frames are more than {gop} frames apart")
    if bad:
        raise PrepError(f"{os.path.basename(path)}: " + "; ".join(bad))


def join_parts(ff, parts, list_path, rate, out, log):
    """Join finished parts without re-encoding. faststart puts the index first for quick opening."""
    with open(list_path, "w", encoding="utf-8") as f:
        f.write("ffconcat version 1.0\n")
        for p, frames in parts:
            f.write(f"file '{os.path.basename(p)}'\n"
                    f"duration {frames * rate['den'] / rate['num']:.9f}\n")
    r = subprocess.run([ff, "-hide_banner", "-nostdin", "-loglevel", "warning", "-y", "-f", "concat", "-safe", "1",
                        "-i", list_path, "-map", "0:v:0", "-c", "copy", "-tag:v", "hvc1", "-video_track_timescale",
                        timescale(rate), "-movflags", "+faststart", "-f", "mp4", out], stdout=log, stderr=log)
    if r.returncode:
        raise PrepError(f"joining the parts failed; see {log.name}")


def decode_check(ff, path):
    """Decode every frame once so a damaged file is never installed."""
    r = subprocess.run([ff, "-hide_banner", "-nostdin", "-v", "error", "-xerror", "-i", path, "-f", "null", "-"],
                       capture_output=True, text=True)
    if r.returncode or r.stderr.strip():
        raise PrepError(f"{os.path.basename(path)} does not decode cleanly: {r.stderr.strip()[:300]}")
