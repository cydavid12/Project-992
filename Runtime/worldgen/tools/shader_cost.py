#!/usr/bin/env python3
"""Counts what a pixel shader is made of, in every render pass that runs it: SPIR-V the engine really compiled, after dead code is removed.
    python3 Runtime/worldgen/tools/shader_cost.py [--old <another checkout, or git archive of one: measured beside this one>] [--json out.json] [name ...]
Names: as in CASES. Needs spirv-tools (apt) and Mesa's software Vulkan (it dumps the modules). The counts are STATIC: every branch counts as if taken, so a run-time early
out does not show here. They are the shader's own share: the same count of an empty material is taken off. They say nothing about milliseconds.
Columns: ALU operations, texture reads, branches of the colour pass / of the pre-pass that writes normals and roughness; inputs = interpolated components.
"""
import argparse, json, os, re, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser(); ap.add_argument("--old"); ap.add_argument("--json"); ap.add_argument("--keep"); ap.add_argument("names", nargs="*")
A = ap.parse_args(); TOP = os.path.abspath(os.path.join(HERE, "../../..")); CASES = {"empty": None}


def cases(root, tag, lods, kinds):
    WG, FA, ST = (os.path.join(os.path.abspath(root), "Runtime", d) for d in ("worldgen/godot/shaders/", "facades/godot/shaders/", "streets/godot/streets/"))
    q = {f"{n}_l{l}": (WG, n, l, -1) for n in ("wall", "facade", "pane", "trim") for l in lods}
    q.update({f"ground_k{k}": (WG, "ground", 0, k) for k in kinds})
    q.update({n: (WG, n, 0, -1) for n in ("awning", "sign", "sheet", "deck_inside")})
    q.update({"f_" + n: (FA, n, 0, -1) for n in ("window", "tower_face", "vitrine", "solid", "stucco", "terrazzo", "leaf", "cloth")})
    q.update({"st_furniture": (ST, "furniture", 0, -1)})
    q.update({"n_" + n: (os.path.join(os.path.abspath(root), "Runtime/nature/godot/shaders/"), n, 0, -1) for n in ("leaf", "leaf_solid", "bark_solid", "cover_solid", "cover", "impostor")})
    q.update({"p_" + n: (os.path.join(os.path.abspath(root), "Runtime/places/miami/shaders/"), n, 0, -1) for n in ("shopglass", "shopart", "shopcut") if os.path.exists(os.path.join(root, "Runtime/places/miami/shaders", n + ".gdshader"))})
    CASES.update({k + tag: v for k, v in q.items() if not A.names or any(x in k for x in A.names)})


cases(TOP, "", range(4), range(5))
if A.old: cases(A.old, " old", [0], [0])


def source(c):
    if c is None: return "shader_type spatial;\nvoid fragment() { ALBEDO = vec3(0.5); ROUGHNESS = 0.7; }"
    d, n, lod, kind = c
    s = open(d + n + ".gdshader").read()
    def inc(m):
        f = m.group(1).strip().strip('"')
        for p in (d + f, d + f + ".inc", os.path.join(d.split("Runtime/")[0], "Runtime/worldgen/godot/shaders", f + ".inc"), os.path.join(d.split("Runtime/")[0], "Runtime/facades/godot/neon", f)):
            if os.path.exists(p): return open(p).read()
        sys.exit("include not found: " + f + " of " + n)
    for _ in range(3): s = re.sub(r'^\s*#include\s+(.+)$', inc, s, flags=re.M)
    i = s.index("\n") + 1
    return s[:i] + (f"#define P992_LOD {lod}\n#define P992_KIND {kind}\n" if "/worldgen/" in d else "") + s[i:]


def mark(s, k):
    s = put(s, "fragment", f"\n ROUGHNESS = min(ROUGHNESS, {7001 + k}.0);\n")
    return put(s, "vertex", f"\n VERTEX.y = min(VERTEX.y, {8001 + k}.0);\n") if "void vertex()" in s else s


def put(s, stage, line):                                                             # a constant no other shader has: it finds the module among the engine's own
    m = re.search(r"void %s\(\)\s*\{" % stage, s); d, i = 1, m.end()
    code = re.sub(r"//[^\n]*", lambda q: " " * len(q.group()), s)
    while d: d += {"{": 1, "}": -1}.get(code[i], 0); i += 1
    return s[:i - 1] + line + "}" + s[i:]


T = A.keep or tempfile.mkdtemp(prefix="p992cost"); os.makedirs(T + "/spv", exist_ok=True)
glob = re.search(r"\[shader_globals\](.*?)(\n\[|\Z)", open(TOP + "/Runtime/app/project.godot").read(), re.S).group(1)
open(T + "/project.godot", "w").write('config_version=5\n[application]\nconfig/name="cost"\n[rendering]\nrenderer/rendering_method="forward_plus"\n[shader_globals]' + glob)
for k, (n, c) in enumerate(CASES.items()): open(f"{T}/{k}.gdshader", "w").write(mark(source(c), k))
open(T + "/t.gd", "w").write("""extends SceneTree
func _initialize():
	var e := WorldEnvironment.new(); e.environment = Environment.new(); e.environment.ssr_enabled = true; e.environment.ssao_enabled = true; root.add_child(e)
	var c := Camera3D.new(); root.add_child(c); root.add_child(DirectionalLight3D.new()); var o := OmniLight3D.new(); root.add_child(o); o.position.z = -2
	for k in %d:
		var s: Shader = load("res://%%d.gdshader" %% k); var a := BoxMesh.new().get_mesh_arrays(); var n: int = a[0].size()
		var col := PackedColorArray(); col.resize(n); col.fill(Color(.6, .5, .4, .5)); a[Mesh.ARRAY_COLOR] = col; a[Mesh.ARRAY_TEX_UV2] = a[Mesh.ARRAY_TEX_UV]
		var q := PackedFloat32Array(); q.resize(n * 4); q.fill(1.0); a[Mesh.ARRAY_CUSTOM0] = q
		var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
		var m := MeshInstance3D.new(); m.mesh = am; var x := ShaderMaterial.new(); x.shader = s; m.material_override = x; root.add_child(m); m.position = Vector3((k %% 8) * .3 - 1., (k / 8) * .3 - .6, -4)
	for i in 6: await process_frame
	quit()
""" % len(CASES))
env = dict(os.environ, MESA_SPIRV_DUMP_PATH=T + "/spv/", MESA_SHADER_CACHE_DISABLE="true")
draw = os.path.abspath(os.path.join(HERE, "../../../Tools/draw"))
out = subprocess.run([draw, "--path", T, "--script", T + "/t.gd", "--resolution", "256x160"], env=env, capture_output=True, text=True); log = out.stdout + out.stderr
bad = [l for l in log.splitlines() if re.search(r"SHADER ERROR|SCRIPT ERROR|error", l, re.I)]
if bad: print("\n".join(bad[:12])); sys.exit(1)

marks = {7001 + k: n for k, n in enumerate(CASES)}; vmark = {8001 + k: n for k, n in enumerate(CASES)}; res = {}; vres = {}
SKIP = re.compile(r"Op(Store|Load|AccessChain|InBoundsAccessChain|Label|Name|Member|Decorate|Type|Constant|Spec|Variable|Function|Return|Kill|Entry|Exec|Cap|Ext|Memory|Source|Selection|Loop|Phi|Composite|VectorShuffle|CopyObject|Undef|Branch|Switch|SampledImage|Image|Unreach|String|ModuleP|Bitcast|ArrayLen)")
for f in os.listdir(T + "/spv"):
    p = T + "/spv/" + f; b = open(p, "rb").read(); w = struct.unpack("<%dI" % (len(b) // 4), b)
    fl = {struct.unpack("<f", struct.pack("<I", x))[0] for x in w if 0x45DAC800 <= x <= 0x45FFE000}
    n = [marks[int(x)] for x in fl if x == int(x) and int(x) in marks]
    vn = [vmark[int(x)] for x in fl if x == int(x) and int(x) in vmark]
    if len(n) + len(vn) != 1: continue
    o = p + ".o"; subprocess.run(["spirv-opt", "-O", p, "-o", o], check=False, capture_output=True)
    d = subprocess.run(["spirv-dis", "--no-color", "--raw-id", o], capture_output=True, text=True).stdout.splitlines()
    if vn:
        if any("OpEntryPoint Vertex" in l for l in d): vres.setdefault(vn[0], []).append(sum(not SKIP.match(m.group(1)) for l in d for m in [re.search(r"(?:= )?(Op\w+)", l)] if m))
        continue
    if not any("OpEntryPoint Fragment" in l for l in d): continue
    ops = [m.group(1) for l in d for m in [re.search(r"(?:= )?(Op\w+)", l)] if m]
    outs = sum("Output" in l and "OpVariable" in l for l in d)
    kind = "motion" if outs == 0 else None
    typ = {m.group(1): m.group(2) for l in d for m in [re.match(r"\s*(%\d+) = OpTypePointer Output (%\d+)", l)] if m}
    ty = {m.group(1): m.group(2) for l in d for m in [re.match(r"\s*(%\d+) = (OpType\w+.*)", l)] if m}
    vec = {k: int(v.split()[-1]) for k, v in ty.items() if v.startswith("OpTypeVector")}
    comp = lambda t: vec.get(t, sum(comp(x) for x in ty[t].split()[1:]) if ty.get(t, "").startswith("OpTypeStruct") else 1)
    pin = {m.group(1): m.group(2) for l in d for m in [re.match(r"\s*(%\d+) = OpTypePointer Input (%\d+)", l)] if m}
    loc = {m.group(1) for l in d for m in [re.match(r"\s*OpDecorate (%\d+) Location", l)] if m}
    ins = sum(comp(pin[m.group(2)]) for l in d for m in [re.match(r"\s*(%\d+) = OpVariable (%\d+) Input", l)] if m and m.group(1) in loc)
    v = {"alu": sum(not SKIP.match(x) for x in ops), "tex": sum("Sample" in x and x != "OpSampledImage" or x == "OpImageFetch" for x in ops), "br": ops.count("OpBranchConditional") + ops.count("OpSwitch"), "in": ins, "outs": outs}
    res.setdefault(n[0], []).append(v)
tab = {}
for n, l in res.items():                                                    # the colour pass is the biggest module, the normal and roughness pass has one or more outputs and no lamps
    l.sort(key=lambda v: v["alu"]); tab[n] = {"all": l}
def pick(n):
    l = tab[n]["all"]; c = l[-1]; q = [v for v in l if v["outs"] and v["alu"] < .5 * tab["empty"]["all"][-1]["alu"] + (c["alu"] - tab["empty"]["all"][-1]["alu"])]
    return c, (max(q, key=lambda v: v["alu"]) if q else None)
E = pick("empty"); O = {}
print(f"{'shader':<20}{'colour: ALU':>12}{'reads':>7}{'branch':>7}{'inputs':>7}   {'pre-pass: ALU':>13}{'reads':>7}{'branch':>7}")
for n in sorted(CASES, key=lambda n: (n.split("_")[0], n)):
    if n not in tab: print(n, "not found"); continue
    c, p = pick(n); e = lambda v, z: {k: v[k] - z[k] for k in ("alu", "tex", "br")}
    O[n] = {"colour": e(c, E[0]), "inputs": c["in"], "prepass": e(p, E[1]) if p and E[1] else None}
    a, b = O[n]["colour"], O[n]["prepass"] or {"alu": "-", "tex": "-", "br": "-"}
    print(f"{n:<20}{a['alu']:>12}{a['tex']:>7}{a['br']:>7}{c['in']:>7}   {b['alu']:>13}{b['tex']:>7}{b['br']:>7}")
print("empty material, absolute: colour", E[0], " pre-pass", E[1])
if A.json: json.dump(O, open(A.json, "w"), indent=1)
for n, l in sorted(vres.items()): print(f"vertex {n:<20} smallest and largest pass: {min(l):>6}{max(l):>7}")
