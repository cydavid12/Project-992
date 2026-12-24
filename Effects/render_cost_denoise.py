"""Open Image Denoise (Apache 2.0) called directly from the copy that ships with Blender. numpy + ctypes; works in or out of Blender.
One call: denoise(colour, albedo, normal) on scene-linear pictures."""
import ctypes as C, glob, os, sys

import numpy as np

_lib = _dev = None


def _open():
    global _lib, _dev
    if _dev: return
    roots = [os.path.dirname(os.path.realpath(sys.executable)), "/opt/blender", "/Applications/Blender.app/Contents/Resources"]
    if "bpy" in sys.modules: roots.insert(0, os.path.dirname(sys.modules["bpy"].app.binary_path)); roots.insert(1, os.path.join(roots[0], "..", "Resources"))
    hit = [p for r in roots for p in sorted(glob.glob(os.path.join(r, "lib", "libOpenImageDenoise.*"))) if ".so" in p or p.endswith(".dylib")]
    if not hit: raise RuntimeError("Open Image Denoise not found beside Blender")
    _lib = C.CDLL(hit[0]); V, S, I, Z = C.c_void_p, C.c_char_p, C.c_int, C.c_size_t
    for n, r, a in (("NewDevice", V, [I]), ("CommitDevice", None, [V]), ("NewBuffer", V, [V, Z]), ("WriteBuffer", None, [V, Z, Z, V]), ("ReadBuffer", None, [V, Z, Z, V]),
                    ("ReleaseBuffer", None, [V]), ("NewFilter", V, [V, S]), ("SetFilterImage", None, [V, S, V, I, Z, Z, Z, Z, Z]), ("SetFilterBool", None, [V, S, C.c_bool]),
                    ("CommitFilter", None, [V]), ("ExecuteFilter", None, [V]), ("ReleaseFilter", None, [V]), ("GetDeviceError", I, [V, C.POINTER(S)])):
        f = getattr(_lib, "oidn" + n); f.restype, f.argtypes = r, a
    _dev = _lib.oidnNewDevice(0); _lib.oidnCommitDevice(_dev); _check()       # 0: the fastest device the library finds


def _check():
    m = C.c_char_p()
    if _lib.oidnGetDeviceError(_dev, C.byref(m)): raise RuntimeError("Open Image Denoise: " + (m.value or b"?").decode())


def _run(images, clean=False, hdr=False):
    h, w, _ = images[0][1].shape; n = h * w * 12; f = _lib.oidnNewFilter(_dev, b"RT"); held = []
    for name, im in images + [(b"output", None)]:
        b = _lib.oidnNewBuffer(_dev, n); held.append(b)
        if im is not None:
            im = np.ascontiguousarray(im, "f4"); _lib.oidnWriteBuffer(b, 0, n, im.ctypes.data)
        _lib.oidnSetFilterImage(f, name, b, 3, w, h, 0, 0, 0)
    _lib.oidnSetFilterBool(f, b"hdr", hdr); _lib.oidnSetFilterBool(f, b"cleanAux", clean)
    _lib.oidnCommitFilter(f); _lib.oidnExecuteFilter(f); _check()
    out = np.empty((h, w, 3), "f4"); _lib.oidnReadBuffer(held[-1], 0, n, out.ctypes.data)
    for b in held: _lib.oidnReleaseBuffer(b)
    _lib.oidnReleaseFilter(f); return out


def denoise(colour, albedo, normal):
    """The guides are cleaned first, then trusted: keeps texture and panel edges that a noisy guide would blur."""
    _open(); a, n = _run([(b"albedo", albedo)]), _run([(b"normal", normal)])
    return _run([(b"color", colour), (b"albedo", a), (b"normal", n)], clean=True, hdr=True)
