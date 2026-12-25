"""Set the transfer flag of KTX2 colour textures to linear, in .ktx2 files and inside .glb files (one byte, no re-encoding). ktxflag.py FILE...
Godot 4.8 decodes sRGB-flagged KTX2 while loading, and its material decodes again: far too dark. The pixels stay sRGB; materials must sample them as source_color."""
import json, struct, sys
MAGIC = b"\xabKTX 20\xbb\r\n\x1a\n"


def patch(b, at):
    assert b[at:at + 12] == MAGIC; p = at + struct.unpack_from("<I", b, at + 48)[0] + 14  # transferFunction in the data format descriptor
    if b[p] == 2: b[p] = 1; return 1
    return 0


for f in sys.argv[1:]:
    b = bytearray(open(f, "rb").read()); n = 0
    if b[:4] == b"glTF":
        L = struct.unpack_from("<I", b, 12)[0]; j = json.loads(b[20:20 + L])
        for i in j.get("images", []):
            if i.get("mimeType") == "image/ktx2": n += patch(b, 28 + L + j["bufferViews"][i["bufferView"]].get("byteOffset", 0))
    else: n = patch(b, 0)
    if n: open(f, "wb").write(b)
