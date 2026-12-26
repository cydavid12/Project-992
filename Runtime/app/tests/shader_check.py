#!/usr/bin/env python3
"""Finds in our shaders what a software renderer forgives and Metal does not. Godot compiles for Metal with fast math: isnan() is always false there, and one NaN pixel spreads
through the upscaler's memory and the glow. Runs in seconds, needs nothing but Python:   python3 Runtime/app/tests/shader_check.py [-v] [part of a file name ...]     exit 0: nothing new
It follows the code from vertex(), fragment(), light(), sky() and main() with the smallest and largest value every expression can have, through calls, branches and loops.
  nan      isnan() and isinf(): use the bits (broken() in worldgen's common.inc)     pow     power of a base that can be below zero, or of zero with an exponent that is not above zero
  div      division by something that can be zero (float)                            dom     sqrt, log, asin, acos outside their domain
  norm     normalize() of something that can be the zero vector                      init    variable, out parameter, varying or picture output read or left without a value
  deriv    texture() or dFdx, dFdy, fwidth where neighbours of the same four pixels may not go: the mip level is rubbish     equal     == between numbers that were worked out
  round    floor() or a hash of COLOR or UV2 as they come: what is the same at all three corners is a hair more or less in every pixel, and the pane is covered with dots
  sinhash  fract(sin(..)): every graphics chip rolls other dice                      samplers  too many textures in one shader
What is known to be safe stands in shader_check.txt:  file | rule | the code as reported | reason. A uniform with a default above zero counts as above zero (materials keep that)."""
import re, sys, os, math, glob
INF = math.inf; T = 1e-30
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(os.path.join(HERE, '../..'))
SKIP = ('/neon/bench_', '/teamb/', '/lab/', '/.godot/', '/tests/', '/test/', '/places/new-york/', '/places/tokyo/')
PLUGGED = [f'{R}/app/{d}/' for d in 'cast venue vehicle nature streets light skyline world package build'.split()]          # copies made by plug_in.sh
RES = {'res://light/': 'light/p992_light/', 'res://streets/': 'streets/godot/streets/', 'res://nature/': 'nature/godot/', 'res://vehicle/': 'vehicle/godot/', 'res://cast/': 'cast/godot/', 'res://venue/': 'venue/godot/', 'res://skyline/': 'skyline/', 'res://': 'app/'}
VARIANTS = {'P992_LOD': ['0', '1', '2', '3'], 'P992_KIND': ['-1', '0', '1', '2', '3', '4']}          # set by worldgen's pack.gd
GLOBALS = {'p992_wetness': (0, 1), 'p992_night': (0, 1), 'p992_snow': (0, 1), 'p992_rain': (0, 1), 'p992_time': (0, INF), 'p992_lit_home': (0, 1), 'p992_lit_office': (0, 1), 'p992_lit_shop': (0, 1), 'p992_flap': (0, 6.3), 'nature_lod': (T, INF), 'nature_reach': (T, INF), 'p992_plain': (0, INF), 'p992_once': (0, 1)}
MAX_TEX = 16

# ---- text
TOK = re.compile(r'(\d+\.\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?|\d+[eE][-+]?\d+|0x[0-9a-fA-F]+|\d+)([uUfF]?)|([A-Za-z_]\w*)|("[^"]*")|(<<=|>>=|<<|>>|\+\+|--|<=|>=|==|!=|&&|\|\||\^\^|[-+*/%&|^]=|[-+*/%<>=!&|^~?:;,.(){}\[\]#@])')
class Tok:
	__slots__ = ('k', 's', 'f', 'l')
	def __init__(t, k, s, f, l): t.k, t.s, t.f, t.l = k, s, f, l
def strip(s): return re.sub(r'"[^"\n]*"|/\*.*?\*/|//[^\n]*', lambda m: m.group(0) if m.group(0)[0] == '"' else '\n' * m.group(0).count('\n'), s, flags=re.S)
CACHE = {}
def lines_of(f):
	if f not in CACHE: CACHE[f] = strip(open(f, encoding='utf8').read()).split('\n')
	return CACHE[f]
def lex(s, f, l):
	out = []
	for m in TOK.finditer(s):
		if m.group(1): out.append(Tok('n' if not (m.group(2) in ('u', 'U') or re.fullmatch(r'\d+|0x\w+', m.group(1))) else 'i', m.group(1), f, l))
		elif m.group(3): out.append(Tok('w', m.group(3), f, l))
		elif m.group(4): out.append(Tok('s', m.group(4), f, l))
		else: out.append(Tok('o', m.group(5), f, l))
	return out
def find(name, d):
	if name.startswith('res://'):
		for p, q in RES.items():
			if name.startswith(p):
				c = os.path.join(R, q, name[len(p):])
				if os.path.exists(c): return c
	for c in (os.path.join(d, name), os.path.join(d, name + '.inc'), f'{R}/worldgen/godot/shaders/{name}.inc'):
		if os.path.exists(c): return c
	return None
def pre(path, macros, out, vary):
	"""Preprocessor: includes, #if, macros."""
	stack = []; L = lines_of(path); i = 0
	while i < len(L):
		s = L[i]; n = i + 1; i += 1
		while s.rstrip().endswith('\\') and i < len(L): s = s.rstrip()[:-1] + ' ' + L[i]; i += 1
		t = s.strip(); live = all(a for a, _ in stack)
		if t.startswith('#'):
			if t.startswith('#[') : continue
			m = re.match(r'#\s*(\w+)\s*(.*)', t); k, a = (m.group(1), m.group(2).strip()) if m else ('', '')
			if k in ('ifdef', 'ifndef'): v = (a in macros) == (k == 'ifdef'); stack.append((v, v)); continue
			if k == 'if': v = bool(cond(a, macros)) if live else False; stack.append((v, v)); continue
			if k == 'elif': _, done = stack.pop(); v = not done and bool(cond(a, macros)); stack.append((v, done or v)); continue
			if k == 'else': _, done = stack.pop(); stack.append((not done, True)); continue
			if k == 'endif': stack.pop(); continue
			if not live: continue
			if k == 'define':
				m = re.match(r'(\w+)(\(([^)]*)\))?\s*(.*)', a); nm = m.group(1)
				if nm in VARIANTS: vary.add(nm)
				if nm in macros and nm in VARIANTS: continue
				macros[nm] = ([x.strip() for x in m.group(3).split(',')] if m.group(2) else None, lex(m.group(4), path, n))
			elif k == 'undef': macros.pop(a, None)
			elif k == 'include':
				f = find(a.strip('"<>'), os.path.dirname(path))
				if f: pre(f, macros, out, vary)
			continue
		if live: out.extend(expand(lex(s, path, n), macros))
def cond(a, macros):
	a = re.sub(r'defined\s*\(?\s*(\w+)\s*\)?', lambda m: '1' if m.group(1) in macros else '0', a)
	a = re.sub(r'[A-Za-z_]\w*', lambda m: (''.join(t.s for t in macros[m.group(0)][1]) or '1') if m.group(0) in macros else '0', a)
	try: return eval(a.replace('&&', ' and ').replace('||', ' or ').replace('!', ' not ').replace(' not =', '!='))
	except Exception: return 0
def expand(ts, macros, depth=0):
	out = []; i = 0
	while i < len(ts):
		t = ts[i]
		if t.k == 'w' and t.s in macros and depth < 6:
			ps, body = macros[t.s]
			if ps is None: out.extend(expand([Tok(b.k, b.s, t.f, t.l) for b in body], macros, depth + 1)); i += 1; continue
			if i + 1 < len(ts) and ts[i + 1].s == '(':
				j = i + 2; d = 1; args = [[]]
				while j < len(ts) and d:
					s = ts[j].s
					if s in '([' and s: d += 1
					if s in ')]' and s: d -= 1
					if d:
						if s == ',' and d == 1: args.append([])
						else: args[-1].append(ts[j])
					j += 1
				mp = dict(zip(ps, args)); b2 = []
				for b in body: b2.extend(mp[b.s] if b.k == 'w' and b.s in mp else [Tok(b.k, b.s, t.f, t.l)])
				out.extend(expand(b2, macros, depth + 1)); i = j; continue
		out.append(t); i += 1
	return out

# ---- grammar: expressions as tuples (kind, token, ...), statements likewise
TYPES = set('void bool int uint float vec2 vec3 vec4 ivec2 ivec3 ivec4 uvec2 uvec3 uvec4 bvec2 bvec3 bvec4 mat2 mat3 mat4 mat2x3 mat3x4 mat4x3 sampler2D sampler2DArray sampler3D samplerCube sampler2DArrayShadow sampler2DShadow usampler2D isampler2D image2D image3D image2DArray uimage2D iimage2D'.split())
QUAL = set('const in out inout uniform varying flat smooth highp mediump lowp global instance shared restrict readonly writeonly coherent layout precise invariant buffer noperspective centroid'.split())
PREC = {'||': 1, '^^': 2, '&&': 3, '|': 4, '^': 5, '&': 6, '==': 7, '!=': 7, '<': 8, '>': 8, '<=': 8, '>=': 8, '<<': 9, '>>': 9, '+': 10, '-': 10, '*': 11, '/': 11, '%': 11}
class Bad(Exception): pass
class P:
	def __init__(p, ts): p.t = ts; p.i = 0; p.structs = {}
	def pk(p, o=0): return p.t[p.i + o].s if p.i + o < len(p.t) else ''
	def nx(p): t = p.t[p.i]; p.i += 1; return t
	def eat(p, s):
		if p.pk() != s: t = p.t[min(p.i, len(p.t) - 1)]; raise Bad(f'{t.f}:{t.l} expected {s} at {t.s}')
		return p.nx()
	def istype(p, o=0): return p.pk(o) in TYPES or p.pk(o) in p.structs
	def args(p, end):
		a = []
		while p.pk() != end:
			a.append(p.asg())
			if p.pk() == ',': p.nx()
		p.eat(end); return a
	def prim(p):
		t = p.nx()
		if t.s == '(': e = p.expr(); p.eat(')')
		elif t.s in ('-', '!', '~', '+'): return ('un', t, p.un())
		elif t.s in ('++', '--'): return ('pre', t, p.un())
		elif t.s == '{': return ('list', t, p.args('}'))
		elif t.k in 'ni': e = ('num', t)
		elif t.k == 'w':
			if p.istype(-1) and p.pk() == '[':
				p.nx(); 
				if p.pk() != ']': p.expr()
				p.eat(']'); p.eat('('); e = ('list', t, p.args(')'))
			elif p.pk() == '(': p.nx(); e = ('call', t, p.args(')'))
			else: e = ('var', t)
		else: raise Bad(f'{t.f}:{t.l} unexpected {t.s}')
		while True:
			s = p.pk()
			if s == '.':
				p.nx(); f = p.nx()
				if p.pk() == '(': p.nx(); p.args(')'); e = ('num', Tok('i', '1', f.f, f.l))
				else: e = ('dot', f, e)
			elif s == '[': o = p.nx(); x = p.expr(); p.eat(']'); e = ('idx', o, e, x)
			elif s in ('++', '--'): o = p.nx(); e = ('post', o, e)
			else: return e
	def un(p): return p.prim()
	def bin(p, m):
		a = p.un()
		while PREC.get(p.pk(), 0) >= m: o = p.nx(); b = p.bin(PREC[o.s] + 1); a = ('bin', o, a, b)
		return a
	def asg(p):
		a = p.bin(1)
		if p.pk() == '?': o = p.nx(); b = p.asg(); p.eat(':'); c = p.asg(); return ('tern', o, a, b, c)
		if p.pk() in ('=', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^=', '<<=', '>>='): o = p.nx(); return ('set', o, a, p.asg())
		return a
	def expr(p):
		a = p.asg()
		while p.pk() == ',': o = p.nx(); a = ('seq', o, a, p.asg())
		return a
	def decl(p):          # after the type
		ds = []; ty = p.nx().s
		arr0 = None
		if p.pk() == '[': 
			p.nx(); arr0 = p.expr() if p.pk() != ']' else 1; p.eat(']')
		while True:
			n = p.nx(); arr = arr0; init = None
			while p.pk() == '[':
				p.nx(); arr = p.expr() if p.pk() != ']' else 1; p.eat(']')
			if p.pk() == '=': p.nx(); init = p.asg()
			ds.append((ty, n, arr, init))
			if p.pk() != ',': break
			p.nx()
		return ds
	def stmt(p):
		s = p.pk(); t = p.t[p.i]
		if s == '{':
			p.nx(); b = []
			while p.pk() != '}': b.append(p.stmt())
			p.nx(); return ('block', t, b)
		if s == ';': p.nx(); return ('block', t, [])
		if s == 'if':
			p.nx(); p.eat('('); c = p.expr(); p.eat(')'); a = p.stmt(); b = None
			if p.pk() == 'else': p.nx(); b = p.stmt()
			return ('if', t, c, a, b)
		if s == 'for':
			p.nx(); p.eat('('); a = p.stmt(); c = p.expr() if p.pk() != ';' else None; p.eat(';'); n = p.expr() if p.pk() != ')' else None; p.eat(')'); return ('for', t, a, c, n, p.stmt())
		if s == 'while': p.nx(); p.eat('('); c = p.expr(); p.eat(')'); return ('for', t, None, c, None, p.stmt())
		if s in ('return', 'discard', 'break', 'continue'):
			p.nx(); e = None
			if p.pk() != ';': e = p.expr()
			p.eat(';'); return (s, t, e)
		if s == 'switch': raise Bad(f'{t.f}:{t.l} switch is not followed')
		while p.pk() in QUAL: p.nx()
		if p.istype() and p.pk(1) not in ('(', '.'): d = p.decl(); p.eat(';'); return ('decl', t, d)
		e = p.expr(); p.eat(';'); return ('expr', t, e)
	def skip(p, a, b):
		d = 0
		while True:
			s = p.nx().s; d += (s == a) - (s == b)
			if d == 0: return
	def unit(p):
		U = {'fn': {}, 'var': {}, 'vary': {}, 'tex': [], 'type': ''}
		while p.i < len(p.t):
			s = p.pk(); q = set(); fmt = ''
			if s == ';': p.nx(); continue
			if s == 'shader_type': p.nx(); U['type'] = p.nx().s; p.eat(';'); continue
			if s in ('render_mode', 'group_uniforms', 'stencil_mode', 'precision', 'extension'):
				while p.pk() != ';': p.nx()
				p.nx(); continue
			if s == 'struct':
				p.nx(); nm = p.nx().s; p.eat('{'); fs = []; p.structs[nm] = fs
				while p.pk() != '}':
					while p.pk() in QUAL: p.nx()
					fs.extend((d[1].s, d[0]) for d in p.decl()); p.eat(';')
				p.nx(); continue
			while p.pk() in QUAL:
				q.add(p.nx().s)
				if p.pk() == '(': p.skip('(', ')')
			if p.pk() == ';': continue
			if 'uniform' in q or 'buffer' in q:
				if not p.istype():          # block of the compute shaders
					p.nx(); p.eat('{'); fs = []
					while p.pk() != '}':
						while p.pk() in QUAL: p.nx()
						fs.extend(p.decl()); p.eat(';')
					p.nx(); inst = p.nx().s if p.pk() != ';' else None
					if inst: 
						p.structs['#' + inst] = [(d[1].s, d[0]) for d in fs]; U['var'][inst] = ('#' + inst, 'uniform', None, None)
						if p.pk() == '[': p.skip('[', ']')
					else:
						for d in fs: U['var'][d[1].s] = (d[0], 'uniform', None, None)
					continue
			if not p.istype(): t = p.t[p.i]; raise Bad(f'{t.f}:{t.l} not understood: {t.s}')
			if p.pk(2) == '(' and 'uniform' not in q and 'varying' not in q:
				ty = p.nx().s; n = p.nx(); p.eat('('); ps = []
				while p.pk() != ')':
					pq = set()
					while p.pk() in QUAL: pq.add(p.nx().s)
					pt = p.nx().s; 
					if pt == 'void' and p.pk() == ')': break
					arr = None; pn = p.nx()
					if p.pk() == '[': p.skip('[', ']'); arr = 1
					ps.append((pt, pn, pq, arr))
					if p.pk() == ',': p.nx()
				p.nx()
				if p.pk() == ';': p.nx(); continue
				U['fn'].setdefault(n.s, []).append((ty, n, ps, p.stmt())); continue
			ty = p.nx().s; 
			if p.pk() in QUAL: p.nx()
			while True:
				n = p.nx(); arr = init = None; hint = None
				while p.pk() == '[': p.nx(); arr = p.expr() if p.pk() != ']' else 1; p.eat(']')
				nomip = False
				if p.pk() == ':':
					p.nx(); h = []
					while p.pk() not in ('=', ';'): h.append(p.nx())
					hs = ''.join(x.s + ',' * (x.k == 'w') for x in h).replace(',(', '('); nomip = 'filter_' in hs and 'mipmap' not in hs; m = re.search(r'hint_range\(([-\d.]+),([-\d.]+)', hs); hint = (float(m.group(1)), float(m.group(2))) if m else None
				if p.pk() == '=': p.nx(); init = p.asg()
				kind = 'uniform' if 'uniform' in q else 'varying' if 'varying' in q else 'out' if 'out' in q else 'in' if 'in' in q else 'const' if 'const' in q else 'var'
				if ty.startswith(('sampler', 'image')): U['tex'].append((ty, n, 'global' in q))
				if kind == 'varying': U['vary'][n.s] = (ty, n, 'flat' in q)
				U['var'][n.s] = (ty, kind, hint, init, 'flat' in q, arr, nomip)
				if p.pk() != ',': break
				p.nx()
			p.eat(';')
		return U

# ---- values: smallest, largest, d = differs between the four pixels of a quad, u = length one, z = surely not the zero vector, c = worked out, not a stored constant; s = fields of a struct
class V:
	__slots__ = ('a', 'b', 'd', 'u', 'z', 'i', 's', 'un', 'raw')
	def __init__(v, a=-INF, b=INF, d=False, u=False, z=False, i=False, s=None, un=False): v.a, v.b, v.d, v.u, v.z, v.i, v.s, v.un, v.raw = a, b, d, u, z, i, s, un, False
	def key(v): return (v.a, v.b, v.d, v.u, v.z, v.i, v.un, v.raw, tuple(sorted((k, x.key()) for k, x in v.s.items())) if v.s else None)
	def no0(v): return v.a > 0 or v.b < 0
	def cp(v, **k):
		n = V(v.a, v.b, v.d, v.u, v.z, v.i, v.s, v.un); n.raw = v.raw
		for x in k: setattr(n, x, k[x])
		return n
def join(a, b, d=False):
	if a is b: return a.cp(d=a.d or d) if d and not a.d else a
	s = None
	if a.s and b.s: s = {k: join(a.s[k], b.s[k], d) for k in a.s if k in b.s}
	return V(min(a.a, b.a), max(a.b, b.b), a.d or b.d or d, a.u and b.u, (a.z or a.no0()) and (b.z or b.no0()), a.i and b.i, s, a.un or b.un)
def mul(x, y):
	if x == 0 or y == 0: return 0.
	return x * y
def rmul(a, b): c = [mul(a.a, b.a), mul(a.a, b.b), mul(a.b, b.a), mul(a.b, b.b)]; return min(c), max(c)
def rdiv(a, b):
	if not b.no0(): return (0., INF) if a.a >= 0 and b.a >= 0 else (-INF, INF)
	c = []
	for x in (a.a, a.b):
		for y in (b.a, b.b): c.append(0. if math.isinf(y) else x / y if abs(x / y if not math.isinf(x) else 0) < 1e300 else math.copysign(INF, x * y))
	return min(c), max(c)
def text(e):
	k = e[0]; t = e[1]
	if k in ('num', 'var'): return t.s
	if k == 'call' or k == 'list': return t.s.replace('{', '') + '(' + ', '.join(map(text, e[2])) + ')'
	if k == 'un' or k == 'pre': return t.s + text(e[2])
	if k == 'post': return text(e[2]) + t.s
	if k == 'dot': return text(e[2]) + '.' + t.s
	if k == 'idx': return text(e[2]) + '[' + text(e[3]) + ']'
	if k == 'tern': return text(e[2]) + ' ? ' + text(e[3]) + ' : ' + text(e[4])
	p = PREC.get(t.s, 0); f = lambda x, r: '(' + text(x) + ')' if x[0] in ('tern', 'set') or x[0] == 'bin' and (PREC[x[1].s] < p or r and PREC[x[1].s] == p) else text(x)
	return f(e[2], 0) + ' ' + t.s + ' ' + f(e[3], 1)
BUILT = {k: V(-1, 1, True, True, True) for k in 'NORMAL VIEW LIGHT TANGENT BINORMAL EYEDIR'.split()}
BUILT.update({'UV': V(d=True), 'UV2': V(d=True), 'COLOR': V(0, 1, True), 'VERTEX': V(d=True), 'FRAGCOORD': V(.5, INF, True), 'SCREEN_UV': V(0, 1, True), 'POINT_COORD': V(0, 1, True), 'ROUGHNESS': V(0, 1, True), 'METALLIC': V(0, 1, True), 'LIGHT_COLOR': V(0, INF, False), 'ATTENUATION': V(0, 1, True), 'SPECULAR_AMOUNT': V(0, INF), 'ALBEDO': V(d=True), 'BACKLIGHT': V(d=True), 'DIFFUSE_LIGHT': V(d=True), 'SPECULAR_LIGHT': V(d=True), 'EMISSION': V(d=True),
	'VIEWPORT_SIZE': V(1, INF), 'SCREEN_PIXEL_SIZE': V(1e-6, 1), 'PI': V(3.1415, 3.1416), 'TAU': V(6.283, 6.2832), 'E': V(2.7, 2.8), 'TIME': V(0, INF), 'FRONT_FACING': V(0, 1, False, i=True), 'LIGHT_IS_DIRECTIONAL': V(0, 1, i=True), 'AT_CUBEMAP_PASS': V(0, 1, i=True), 'INSTANCE_ID': V(0, INF, i=True), 'VERTEX_ID': V(0, INF, i=True), 'gl_GlobalInvocationID': V(0, INF, True, i=True), 'gl_LocalInvocationID': V(0, 64, True, i=True), 'gl_LocalInvocationIndex': V(0, 512, True, i=True), 'gl_WorkGroupID': V(0, INF, True, i=True), 'gl_FragCoord': V(.5, INF, True), 'gl_InstanceIndex': V(0, INF, i=True), 'gl_VertexIndex': V(0, INF, i=True), 'gl_PointCoord': V(0, 1, True), 'true': V(1, 1, i=True), 'false': V(0, 0, i=True), 'CUSTOM0': V(d=True), 'CUSTOM1': V(d=True)})
DERIV = {'texture', 'dFdx', 'dFdy', 'fwidth', 'dFdxFine', 'dFdyFine', 'fwidthFine', 'dFdxCoarse', 'dFdyCoarse', 'fwidthCoarse', 'textureProj'}
QUADSAFE = {'quad_all'}
def has(st, kinds):
	if st is None or not isinstance(st, tuple): return False
	if st[0] in kinds: return True
	if st[0] in ('return', 'discard', 'break', 'continue'): return False
	return any(has(x, kinds) or isinstance(x, list) and any(has(y, kinds) for y in x) for x in st[2:])
def ends(st):
	if st is None: return False
	if st[0] in ('return', 'discard', 'break', 'continue'): return True
	if st[0] == 'block': return any(ends(x) for x in st[2])
	if st[0] == 'if': return ends(st[3]) and ends(st[4])
	return False

class Run:
	def __init__(r, unit, structs, rep): r.U, r.S, r.rep = unit, structs, rep; r.memo = {}; r.quiet = 0; r.ctl = False; r.depth = 0; r.stage = ''; r.loops = []; r.stack = []
	def hit(r, rule, e, what=None):
		if r.quiet: return
		t = e[1]; r.rep(rule, t.f, t.l, what or text(e))
	def of_type(r, ty, d, **k):
		if ty in r.S: return V(d=d, s={n: r.of_type(t, d, **k) for n, t in r.S[ty]}, **k)
		return V(d=d, i=ty.startswith(('int', 'ivec', 'uint', 'uvec', 'bool', 'bvec')), a=0 if ty.startswith(('u', 'b')) else -INF, b=1 if ty.startswith('b') else INF, **k)
	def globals(r, stage):
		g = {}
		for n, v in r.U['var'].items():
			ty, kind, hint, init = v[:4]
			if ty.startswith('sampler'): g[n] = V(u=v[6] if len(v) > 6 else False); continue
			if n in GLOBALS: g[n] = V(*map(float, GLOBALS[n])); continue
			if kind == 'const' or kind == 'var':
				g[n] = r.ev(init, g) if init else r.of_type(ty, False)
			elif kind == 'uniform':
				x = r.of_type(ty, False)
				if hint: x = V(*hint)
				elif init and not x.i:
					y = r.ev(init, g); x = V(T, INF) if y.a > 0 else V(0, INF) if y.a >= 0 and y.b > 0 else x
				g[n] = x
			elif kind == 'varying':
				x = r.of_type(ty, stage != 'vertex' and not v[4]); g[n] = r.vout[n].cp(d=x.d, u=False, z=r.vout[n].z) if stage != 'vertex' and n in r.vout else x.cp(un=stage == 'vertex')
			elif kind == 'in': g[n] = r.of_type(ty, not v[4])
			else: g[n] = r.of_type(ty, True, un=kind == 'out')
		return g
	# ---- expressions
	def get(r, n, env, e=None):
		if n in env: return env[n]
		if n in BUILT:
			b = BUILT[n]
			if r.stage == 'vertex' and n in ('UV', 'NORMAL', 'COLOR'): return b
			return b
		return V(d=False if n.isupper() and n.endswith('MATRIX') else n.isupper())
	def ev(r, e, env):
		v = r.ev1(e, env)
		if e[0] in ('dot', 'call', 'idx') and '#' + text(e) in env: q = env['#' + text(e)]; v = v.cp(a=max(v.a, q.a), b=min(v.b, q.b)) if max(v.a, q.a) <= min(v.b, q.b) else v
		if v.raw != (r.stage == 'fragment' and r.raw(e, env)): v = v.cp(raw=not v.raw)
		return v
	def raw(r, e, env):          # made of COLOR or UV2 without being brought to a whole step
		k = e[0]
		if k == 'var': return e[1].s in ('COLOR', 'UV2') or e[1].s in env and env[e[1].s].raw
		if k == 'dot': return r.raw(e[2], env)
		if k == 'tern': return r.raw(e[3], env) or r.raw(e[4], env)
		if k == 'bin': return e[1].s in '+-*/' and (r.raw(e[2], env) or r.raw(e[3], env))
		return k == 'call' and e[1].s in ('vec2', 'vec3', 'vec4') and any(r.raw(x, env) for x in e[2])
	def ev1(r, e, env):
		k = e[0]; t = e[1]
		if k == 'num': x = float(int(t.s, 0)) if t.k == 'i' else float(t.s); return V(x, x, i=t.k == 'i')
		if k == 'var':
			v = r.get(t.s, env)
			if v.un: r.hit('init', e, t.s + ' has no value yet'); env[t.s] = v = v.cp(un=False)
			return v
		if k == 'dot':
			b = r.evq(e[2], env)
			if b.s and t.s in b.s: return b.s[t.s]
			if b.un: r.hit('init', e, text(e) + ' has no value yet')
			return V(b.a, b.b, b.d, False, b.no0(), b.i) if not (b.u and len(t.s) == 3) and not (b.z and len(t.s) == 3) else b
		if k == 'idx': b = r.evq(e[2], env); i = r.ev(e[3], env); return V(b.a, b.b, b.d or i.d, False, b.no0(), b.i, b.s)
		if k == 'list': vs = [r.ev(x, env) for x in e[2]]; o = vs[0]; [o := join(o, x) for x in vs[1:]]; return o
		if k == 'seq': r.ev(e[2], env); return r.ev(e[3], env)
		if k == 'un':
			v = r.ev(e[2], env)
			if t.s == '-': return V(-v.b, -v.a, v.d, v.u, v.z, v.i)
			if t.s == '!': return V(0, 1, v.d, i=True)
			return v
		if k in ('pre', 'post'):
			v = r.ev(e[2], env); o = V(v.a + (1 if t.s == '++' else -1), v.b + (1 if t.s == '++' else -1), v.d, i=v.i); r.put(e[2], o, env); return o if k == 'pre' else v
		if k == 'tern':
			c = r.ev(e[2], env); old = r.ctl; r.ctl = old or c.d
			a = dict(env); r.refine(e[2], a, True); b = dict(env); r.refine(e[2], b, False)
			if c.a == c.b == 1: b = None
			if c.a == c.b == 0: a = None
			x = r.ev(e[3], a) if a else None; y = r.ev(e[4], b) if b else None; r.ctl = old
			o = y if x is None else x if y is None else join(x, y, c.d); q = e[2]
			if q[0] == 'bin' and q[1].s == '<' and q[2][0] == 'call' and q[2][1].s == 'abs' and text(q[2][2][0]) == text(e[4]) and x is not None and x.no0(): o = o.cp(z=True)          # abs(x) < 1e-6 ? 1e-6 : x
			return o
		if k == 'set':
			o = t.s
			if o == '=': v = r.ev(e[3], env); r.put(e[2], v, env); return v
			v = r.arith(('bin', Tok('o', o[:-1], t.f, t.l), e[2], e[3]), env); r.put(e[2], v, env); return v
		if k == 'bin': return r.arith(e, env)
		if k == 'call': return r.call(e, env)
		raise Bad(k)
	def evq(r, e, env):          # base of a member: only the member asked for must have a value
		if e[0] == 'var': return r.get(e[1].s, env)
		return r.ev(e, env)
	def arith(r, e, env):
		o = e[1].s
		if o in ('&&', '||'):
			a = r.ev(e[2], env); n = dict(env); r.refine(e[2], n, o == '&&'); old = r.ctl; r.ctl = old or a.d; b = r.ev(e[3], n); r.ctl = old
			return V(min(a.a, b.a) if o == '&&' else max(a.a, b.a), min(a.b, b.b) if o == '&&' else max(a.b, b.b), a.d or b.d, i=True)
		a = r.ev(e[2], env); b = r.ev(e[3], env); d = a.d or b.d; i = a.i and b.i; same = text(e[2]) == text(e[3])
		if o in ('==', '!='):
			if not i and (a.d or b.d) and not r.picked(e[2], e[3], env) and not r.picked(e[3], e[2], env) and not (a.a == a.b and e[2][0] == 'num' and r.exact(e[3], env) or b.a == b.b and r.exact(e[2], env)): r.hit('equal', e)
			if a.b < b.a or b.b < a.a: return V(o == '!=', o == '!=', d, i=True)
			if a.a == a.b == b.a == b.b: return V(o == '==', o == '==', d, i=True)
			return V(0, 1, d, i=True)
		if o in ('<', '>', '<=', '>='):
			if o in ('>', '>='): a, b = b, a; o = '<' if o == '>' else '<='
			if a.b < b.a or o == '<=' and a.b <= b.a: return V(1, 1, d, i=True)
			if a.a > b.b or o == '<' and a.a >= b.b: return V(0, 0, d, i=True)
			return V(0, 1, d, i=True)
		if o == '+':
			big = a if a.u else b if b.u else None; sm = b if big is a else a
			z = big is not None and not (a.u and b.u) or a.a >= 0 and b.a >= 0 and (a.z or b.z) or r.const(e[2]) and (a.z or a.no0()) or r.const(e[3]) and (b.z or b.no0())
			return V(a.a + b.a if not (math.isinf(a.a) and math.isinf(b.a) and a.a != b.a) else -INF, a.b + b.b, d, False, z, i)
		if o == '-':
			if same: return V(0, 0, d, i=i)
			big = a if a.u else b if b.u else None; sm = b if big is a else a
			lo = a.a - b.b if not (math.isinf(a.a) and math.isinf(b.b) and a.a == b.b) else -INF; hi = a.b - b.a if not (math.isinf(a.b) and math.isinf(b.a) and a.b == b.a) else INF
			if r.floorof(e[3], e[2]): lo, hi = 0., 1.
			return V(lo, hi, d, False, big is not None and max(abs(sm.a), abs(sm.b)) < .5, i)
		if o == '*':
			la = text(e[2]).endswith('MATRIX') or text(e[2]).startswith(('mat3(', 'inverse(')); lb = text(e[3]).endswith('MATRIX')
			if la or lb or 'MATRIX' in text(e[2]) and not a.no0():          # a matrix keeps a direction a direction (no scale of zero)
				v = b if la or not lb else a; vec = e[3] if la or not lb else e[2]
				return V(d=d, z=v.z or v.u or r.dirv(vec, env))
			if same: m = max(abs(a.a), abs(a.b)); return V(0 if not a.no0() else min(a.a * a.a, a.b * a.b) or T, m * m if not math.isinf(m) else INF, d, i=i)
			lo, hi = rmul(a, b); 
			if a.no0() and b.no0() and lo == 0: lo = T
			if lo < 0:          # .5 * x * x: factors in pairs
				f = []; q = e
				while q[0] == 'bin' and q[1].s == '*': f.append(q[3]); q = q[2]
				f.append(q); names = [text(x) for x in f]; odd = [x for x, m in zip(f, names) if names.count(m) % 2]; r.quiet += 1
				if len(odd) < len(f) and all(r.ev(x, dict(env)).a >= 0 for x in odd): lo = 0.
				r.quiet -= 1
			return V(lo, hi, d, a.u and abs(b.a) == 1 == abs(b.b), (a.z or a.no0()) and (b.z or b.no0()), i)
		if o == '/':
			if not i and not b.no0() and not b.z and b.d: r.hit('div', e, text(('bin', e[1], e[2], e[3])))
			if i: return V(-INF if a.a < 0 else 0, a.b, d, i=True)
			lo, hi = rdiv(a, b); 
			if a.no0() and lo == 0: lo = T
			return V(lo, hi, d, False, a.z and b.no0(), i)
		if o == '%': return V(-max(abs(b.a), abs(b.b)) if a.a < 0 else 0, max(abs(b.a), abs(b.b)), d, i=True)
		return V(0 if a.a >= 0 and b.a >= 0 else -INF, INF, d, i=True)
	def const(r, e): return e[0] == 'num' or e[0] == 'un' and r.const(e[2]) or e[0] == 'call' and e[1].s.startswith('vec') and all(r.const(x) for x in e[2])
	def picked(r, x, y, env):          # t = min(k.x, k.y); t == k.y: min() gives back one of its values unchanged
		while y[0] in ('dot', 'idx'): y = y[2]
		return x[0] == 'var' and y[0] == 'var' and y[1].s in env.get('@' + x[1].s, ())
	def names(r, x, out): 
		if isinstance(x, tuple):
			if x[0] == 'var': out.add(x[1].s)
			for y in x[2:]: r.names(y, out)
		elif isinstance(x, list):
			for y in x: r.names(y, out)
		return out
	def floorof(r, f, x): return f[0] == 'call' and f[1].s == 'floor' and text(f[2][0]) == text(x)
	def dirv(r, e, env):          # vec4(direction, 0)
		return e[0] == 'call' and e[1].s in ('vec4', 'vec3') and any(q.z or q.u or q.no0() for q in [r.ev(x, env) for x in e[2][:1 if len(e[2]) == 2 else 3]])
	def exact(r, e, env): return e[0] in ('call',) and e[1].s in ('floor', 'round', 'step', 'sign', 'mod') or e[0] == 'dot' and text(e).startswith('PROJECTION') or 'MATRIX' in text(e)
	def put(r, l, v, env):
		k = l[0]
		if k == 'var': env[l[1].s] = v.cp(d=v.d or r.ctl, un=False, i=r.get(l[1].s, env).i if l[1].s in env else v.i); return
		if k == 'dot':
			b = r.evq(l[2], env); f = l[1].s
			if b.s and f in b.s: s = dict(b.s); s[f] = v.cp(d=v.d or r.ctl, un=False); r.put(l[2], b.cp(s=s, un=False), env); return
			n = V(v.a, v.b, v.d, i=b.i) if b.un else join(b, v); n.u = False; n.z = v.no0() or b.z and b.u is False and v.no0(); n.un = False; r.put(l[2], n, env); return
		if k == 'idx': b = r.evq(l[2], env); i = r.ev(l[3], env); r.put(l[2], (join(b, v) if not b.un else v).cp(un=False, u=False, z=False, d=b.d or v.d or i.d), env); return
	def refine(r, e, env, yes):
		k = e[0]
		if k == 'un' and e[1].s == '!': return r.refine(e[2], env, not yes)
		if k == 'bin' and e[1].s in ('&&', '||'):
			if (e[1].s == '&&') == yes: r.refine(e[2], env, yes); r.refine(e[3], env, yes)
			return
		if k != 'bin' or e[1].s not in ('<', '>', '<=', '>=', '==', '!='): return
		o = e[1].s
		if not yes: o = {'<': '>=', '>': '<=', '<=': '>', '>=': '<', '==': '!=', '!=': '=='}[o]
		for a, b, q in ((e[2], e[3], o), (e[3], e[2], {'<': '>', '>': '<', '<=': '>=', '>=': '<='}.get(o, o))):
			r.quiet += 1; x = r.ev(a, dict(env)); y = r.ev(b, dict(env)); r.quiet -= 1
			lo, hi = x.a, x.b
			if q in ('<', '<=', '=='): hi = min(hi, y.b if q != '<' or y.b != 0 else -T)
			if q in ('>', '>=', '=='): lo = max(lo, y.a if q != '>' or y.a != 0 else T)
			if q == '!=' and y.a == y.b == 0 and x.a == 0: lo = T
			if (lo, hi) == (x.a, x.b) or lo > hi: continue
			env['#' + text(a)] = V(lo, hi)
			if a[0] == 'var' and a[1].s in env: env[a[1].s] = env[a[1].s].cp(a=lo, b=hi)
			elif a[0] == 'dot' and a[2][0] == 'var' and a[2][1].s in env and env[a[2][1].s].s: v = env[a[2][1].s]; s = dict(v.s); s[a[1].s] = V(lo, hi, x.d); env[a[2][1].s] = v.cp(s=s)
			elif a[0] == 'call' and a[1].s in ('length', 'dot') and lo > 0 and a[2][0][0] == 'var' and a[2][0][1].s in env: env[a[2][0][1].s] = env[a[2][0][1].s].cp(z=True)
	def known(r, e, v, env):          # what an `if` has said about this very expression, unless something in it was written since (blocks forget on writing)
		q = env.get('#' + text(e)) if e[0] in ('dot', 'call') else None
		return v if q is None else v.cp(a=max(v.a, q.a), b=min(v.b, q.b)) if max(v.a, q.a) <= min(v.b, q.b) else v
	# ---- calls
	def call(r, e, env):
		n = e[1].s; A = e[2]
		if n in r.U['fn']: return r.user(e, env)
		vs = [r.ev(x, env) for x in A]; vs = [r.known(x, v, env) for x, v in zip(A, vs)]; d = any(v.d for v in vs); a = vs[0] if vs else V(); z = lambda v: v.z or v.no0()
		if n in ('floor', 'int') and r.stage == 'fragment' and r.names(A[0], set()) & {'COLOR', 'UV2'} and not (A[0][0] == 'bin' and A[0][1].s == '+' and (r.const(A[0][2]) or r.const(A[0][3]))): r.hit('round', e)
		if n in ('isnan', 'isinf'): r.hit('nan', e); return V(0, 1, d, i=True)
		if n in DERIV and r.stage not in ('vertex', 'main') and r.ctl and not (n == 'texture' and a.u): r.hit('deriv', e)
		if n in ('texture', 'textureLod', 'textureGrad', 'texelFetch', 'textureGather', 'imageLoad', 'textureProj'): return V(d=True) if r.signed(A[0]) else V(0, INF if r.stage == 'main' or text(A[0]) in r.hdr else 1, True)
		if n in ('dFdx', 'dFdy'): return V(d=True)
		if n in ('fwidth', 'fwidthFine', 'fwidthCoarse'): return V(0, INF, True)
		if n.startswith('dFd'): return V(d=True)
		if n in ('vec2', 'vec3', 'vec4', 'ivec2', 'ivec3', 'ivec4', 'uvec2', 'uvec3', 'uvec4', 'float', 'int', 'uint', 'bool', 'bvec2', 'bvec3', 'bvec4'):
			o = vs[0]
			for v in vs[1:]: o = join(o, v)
			i = n[0] in 'iub'; return V(o.a if n[0] != 'u' else max(0, o.a), o.b, d, len(vs) == 1 and o.u, any(z(v) for v in vs), i)
		if n in r.S: s = {f[0]: v for f, v in zip(r.S[n], vs)}; return V(d=d, s=s)
		if n.startswith('mat'): return V(d=d)
		if n == 'normalize':
			if a.d and not (z(a) or r.dirv(A[0], env)): r.hit('norm', e)
			return V(-1, 1, d, True, True)
		if n == 'pow':
			b = vs[1]
			if (a.a < 0 or a.a == 0 and b.a < 0) and a.d: r.hit('pow', e)
			lo = 0. if a.b > 1 or b.a >= 0 else 0.; hi = 1. if a.b <= 1 and b.a >= 0 else INF
			if a.a > 0: lo = min(max(a.a, 0) ** b.b if not math.isinf(b.b) else 0, max(a.a, 0) ** b.a if not math.isinf(b.a) else 0) or T
			if a.a >= 0 and not math.isinf(a.b) and not math.isinf(b.b) and b.a >= 0:
				try: hi = max(1. if b.a == 0 else 0, a.b ** b.b, a.b ** b.a)
				except OverflowError: hi = INF
			return V(lo, hi, d, z=z(a))
		if n == 'sqrt':
			if a.a < 0 and a.d: r.hit('dom', e)
			return V(math.sqrt(max(a.a, 0)), math.sqrt(a.b) if 0 <= a.b < INF else INF, d)
		if n == 'inversesqrt':
			if a.a <= 0 and a.d: r.hit('dom', e)
			return V(T, INF, d)
		if n in ('log', 'log2'):
			if a.a <= 0 and a.d: r.hit('dom', e)
			f = math.log if n == 'log' else math.log2; return V(f(a.a) if a.a > 0 else -INF, f(a.b) if 0 < a.b < INF else INF, d)
		if n in ('asin', 'acos'):
			if a.a < -1 or a.b > 1 or a.u is False and False: r.hit('dom', e)
			return V(-1.571, 1.571, d) if n == 'asin' else V(0, 3.1416, d)
		if n == 'atan': return V(-3.1416, 3.1416, d)
		if n in ('exp', 'exp2'):
			f = lambda x: 0 if x < -300 else INF if x > 300 else (math.exp(x) if n == 'exp' else 2. ** x); return V(f(a.a), f(a.b), d) if a.a > -80 else V(0, f(a.b), d)
		if n == 'max':
			b = vs[1]; return V(max(a.a, b.a), max(a.b, b.b), d, False, max(a.a, b.a) > 0 or a.a >= 0 and b.a >= 0 and (a.z or b.z), a.i and b.i)
		if n == 'min': b = vs[1]; return V(min(a.a, b.a), min(a.b, b.b), d, False, False, a.i and b.i)
		if n == 'clamp': return V(min(max(a.a, vs[1].a), vs[2].b), min(max(a.b, vs[1].a), vs[2].b), d, False, False, a.i)
		if n == 'mix':
			b, c = vs[1], vs[2]
			if c.a >= 0 and c.b <= 1: return V(min(a.a, b.a), max(a.b, b.b), d, False, a.no0() and b.no0() and (a.a > 0) == (b.a > 0) or a.u != b.u and (a.z or b.z) or r.const(A[1]) and a.u)
			return V(d=d)
		if n == 'smoothstep': return V(0, 1, d)
		if n == 'step': return V(1, 1, d) if vs[1].a >= a.b else V(0, 0, d) if vs[1].b < a.a else V(0, 1, d)
		if n == 'fract': return V(0, 1, d)
		if n in ('floor', 'round', 'ceil', 'trunc'): f = lambda x, g: x if math.isinf(x) else float(g(x)); return V(f(a.a, math.floor), f(a.b, math.ceil if n != 'floor' else math.floor), d, i=a.i)
		if n == 'abs': return V(0 if a.a <= 0 <= a.b else min(abs(a.a), abs(a.b)), max(abs(a.a), abs(a.b)), d, a.u, a.z, a.i)
		if n == 'sign': return V(-1 if a.a < 0 else 0 if a.a <= 0 else 1, 1 if a.b > 0 else 0 if a.b >= 0 else -1, d)
		if n in ('sin', 'cos'): return V(-1, 1, d)
		if n in ('tanh', 'sinh', 'cosh', 'tan'): return V(0 if a.a >= 0 else -INF, INF, d) if n != 'tanh' else V(0 if a.a >= 0 else -1, 1, d)
		if n == 'mod': return V(0, max(vs[1].b, 0), d, i=a.i)
		if n == 'length': return V(T if z(a) else 0, 1.0001 if a.u else INF if math.isinf(max(abs(a.a), abs(a.b))) else 2. * max(abs(a.a), abs(a.b)), d)
		if n == 'distance': return V(0, INF, d)
		if n == 'dot':
			b = vs[1]
			if text(A[0]) == text(A[1]): return V(T if z(a) else 0, 1.0001 if a.u else INF, d)
			if a.u and b.u: return V(-1.0001, 1.0001, d)          # two directions of length "one": the product can be a hair above it
			if a.a >= 0 and b.a >= 0: return V(0, INF if math.isinf(a.b) or math.isinf(b.b) else 4 * mul(a.b, b.b), d)
			lo, hi = rmul(a, b); return V(4 * lo if lo < 0 else 0, 4 * hi if hi > 0 else 0, d)
		if n in ('cross', 'reflect', 'refract', 'faceforward'): return V(-1, 1, d, n == 'reflect' and vs[0].u and vs[1].u, n == 'reflect' and vs[0].u and vs[1].u) if all(v.u for v in vs[:2]) else V(d=d)
		if n in ('lessThan', 'greaterThan', 'lessThanEqual', 'greaterThanEqual', 'equal', 'notEqual', 'any', 'all', 'not'): return V(0, 1, d, i=True)
		if n in ('textureSize', 'imageSize'): return V(1, 16384, i=True)
		if n in ('imageStore', 'barrier', 'atomicAdd', 'memoryBarrierShared', 'memoryBarrier', 'memoryBarrierImage', 'groupMemoryBarrier'): return V(0, INF, True, i=True)
		if n in ('floatBitsToUint', 'floatBitsToInt', 'uintBitsToFloat', 'intBitsToFloat', 'transpose', 'inverse', 'determinant', 'bitCount', 'unpackHalf2x16', 'packHalf2x16', 'findMSB', 'findLSB', 'unpackUnorm4x8', 'packUnorm4x8', 'unpackSnorm4x8', 'outerProduct', 'bitfieldExtract', 'modf', 'radians', 'degrees', 'fma', 'ldexp'): return V(d=d, i=n.startswith('float'))
		if n == 'emit_subparticle' : return V()
		r.unknown.add(n); return V(d=d)
	hdr = set()
	unknown = set()
	def signed(r, e):          # float textures of the compute shaders may hold anything; hint_default textures of materials are 0..1
		return r.stage == 'main'
	def user(r, e, env):
		n = e[1].s
		if r.stage == 'fragment' and re.fullmatch(r'(n_)?(h|hash|rnd)_?\d*', n) and any(r.raw(x, env) for x in e[2]): r.hit('round', e)
		cand = [f for f in r.U['fn'][n] if len(f[2]) == len(e[2])] or r.U['fn'][n]; f = cand[0]; ty, tok, ps, body = f
		loc = {}; outs = []
		glob = {k: v for k, v in env.items() if k in r.U['var'] or k in BUILT}
		d = False
		for (pt, pn, pq, arr), x in zip(ps, e[2]):
			if 'out' in pq: v = r.of_type(pt, False, un=True); outs.append((pn.s, x))
			else:
				v = r.known(x, r.ev(x, env), env); d = d or v.d
				if v.s is None and pt in r.S: v = r.of_type(pt, True)
				if pt.startswith(('int', 'ivec', 'uint', 'uvec', 'bool')): v = v.cp(i=True)
				elif not pt.startswith('sampler') and v.i: v = v.cp(i=False)
				if 'inout' in pq: outs.append((pn.s, x))
			loc[pn.s] = v.cp(un='out' in pq and 'inout' not in pq)
		if n in r.stack or len(r.stack) > 14: return r.of_type(ty, True)
		key = (n, r.stage, r.ctl, r.quiet > 0, tuple(loc[p[1].s].key() for p in ps), tuple(sorted((k, v.key()) for k, v in glob.items() if r.U['var'].get(k, ('', ''))[1] in ('var', 'varying', 'out'))))
		if key in r.memo: rv, le = r.memo[key]
		else:
			le = dict(glob); le.update(loc); r.stack.append(n); old = r.ctl; oldl = r.loops; r.loops = []; ret = []; r.rets, oldr = ret, getattr(r, 'rets', None)
			r.st(body, le); r.ctl = old; r.loops = oldl; r.rets = oldr; r.stack.pop()
			rv = None
			for v in ret: rv = v if rv is None else join(rv, v)
			rv = rv or r.of_type(ty, d)
			if len(ret) > 1 and d: rv = rv.cp(d=True)
			for on, _ in outs:
				if le.get(on, V()).un: r.hit('init', ('var', tok), f'{n}() leaves {on} without a value')
			r.memo[key] = (rv, le)
		for on, x in outs: r.put(x, le.get(on, V(d=True)).cp(un=False), env)
		for k in glob:
			if r.U['var'].get(k, ('', ''))[1] in ('var', 'varying', 'out') or k in BUILT: env[k] = le.get(k, env[k])
		if n in QUADSAFE: rv = V(0, 1, False, i=True)
		if not ty.startswith(('int', 'ivec', 'uint', 'bool')): rv = rv.cp(i=False)
		return rv
	# ---- statements
	def forget(r, env, st):          # drop what an `if` said about expressions whose parts are written now
		ks = [k for k in env if k[0] == '#']
		if ks:
			w = r.written(st)
			for k in ks:
				if any(re.search(r'\b' + re.escape(x) + r'\b', k) for x in w): del env[k]
	def written(r, x, out=None):
		out = set() if out is None else out
		if isinstance(x, tuple):
			if x[0] in ('set', 'pre', 'post'):
				y = x[2]
				while y[0] in ('dot', 'idx'): y = y[2]
				if y[0] == 'var': out.add(y[1].s)
			if x[0] == 'call' and x[1].s in r.U['fn']:
				for f in r.U['fn'][x[1].s]:
					for q, a in zip(f[2], x[2]):
						if q[2] & {'out', 'inout'}:
							y = a
							while y[0] in ('dot', 'idx'): y = y[2]
							if y[0] == 'var': out.add(y[1].s)
			if x[0] == 'decl':
				for d in x[2]: out.add(d[1].s)
			for y in x[2:]: r.written(y, out)
		elif isinstance(x, list):
			for y in x: r.written(y, out)
		return out
	def st(r, s, env):
		"""False: nothing goes on behind it."""
		k = s[0]
		if k == 'block':
			for i, x in enumerate(s[2]):
				if not r.st(x, env): return False
			return True
		if k == 'decl':
			for ty, n, arr, init in s[2]:
				if arr not in (None, 1): r.ev(arr, env)
				if init is None: env[n.s] = r.of_type(ty, False, un=True); 
				else:
					v = r.known(init, r.ev(init, env), env); fi = ty.startswith(('int', 'ivec', 'uint', 'uvec', 'bool', 'bvec')); r.forget(env, s); env[n.s] = v.cp(i=fi, un=False, d=v.d)
					if init[0] == 'call' and init[1].s in ('min', 'max'): env['@' + n.s] = r.names(init, set())
			return True
		if k == 'expr':
			v = r.ev(s[2], env); r.forget(env, s); e = s[2]
			while e[0] == 'seq': e = e[3]
			if e[0] == 'set' and e[2][0] == 'dot' and len(e[2][1].s) == 1: env['#' + text(e[2])] = V(v.a, v.b)
			return True
		if k == 'return':
			if s[2] is not None: r.rets.append(r.known(s[2], r.ev(s[2], env), env))
			return False
		if k == 'discard': return False
		if k in ('break', 'continue'):
			if r.loops: r.loops[-1].append(dict(env))
			return False
		if k == 'if':
			c = r.ev(s[2], env); old = r.ctl; a = dict(env); b = dict(env); r.refine(s[2], a, True); r.refine(s[2], b, False)
			inner = old or c.d; go_a = go_b = True
			if c.a >= 1: b = None
			if c.b <= 0: a = None
			if a is not None: r.ctl = inner; go_a = r.st(s[3], a); r.ctl = old
			if b is not None and s[4]: r.ctl = inner; go_b = r.st(s[4], b); r.ctl = old
			a = a if a is not None and go_a else None; b = b if b is not None and go_b else None
			if a is None and b is None: return False
			if (a is None or b is None) and c.d and r.leaves(s): r.ctl = True          # neighbours may have left
			env_n = a if b is None else b if a is None else r.merge(a, b, c.d and r.written(s[3:]) | set(BUILT))
			env.clear(); env.update(env_n); return True
		if k == 'for':
			if s[2]: r.st(s[2], env)
			w = r.written(s[3:]); r.forget(env, s); cd = False
			r.quiet += 1; old = r.ctl
			for turn in range(3):          # widen what grows
				n = dict(env); r.loops.append([]); 
				if s[3]: r.refine(s[3], n, True); cd = cd or r.ev(s[3], dict(n)).d
				g = r.st(s[5], n); extra = r.loops.pop(); outs = ([n] if g else []) + extra
				for q in outs:
					if s[4]: r.ev(s[4], q)
					for x in w:
						if x in env and x in q:
							o = env[x]; j = join(o, q[x]) if not o.un else q[x] if not q[x].un else o
							if turn and not o.un: j = j.cp(a=o.a if j.a >= o.a else 0. if j.a >= 0 else T if j.a > 0 else -INF, b=o.b if j.b <= o.b else INF)
							env[x] = j
				r.ctl = old
			r.quiet -= 1
			n = dict(env); r.loops.append([])
			if s[3]: r.ev(s[3], dict(n)); r.refine(s[3], n, True)
			r.ctl = old or cd; r.st(s[5], n); r.loops.pop(); r.ctl = old
			return True
		raise Bad(k)
	def leaves(r, s): return has(s[3], ('return', 'break', 'continue')) or has(s[4], ('return', 'break', 'continue'))
	def merge(r, a, b, d):
		o = {}
		for k in a:
			if k in b: o[k] = a[k] if a[k] is b[k] or k[0] == '@' else join(a[k], b[k], bool(d) and k in d and a[k].key() != b[k].key()) if k[0] != '#' else join(a[k], b[k])
		return o
	def go(r):
		r.vout = {}; F = r.U['fn']
		for stage, name in (('vertex', 'vertex'), ('fragment', 'fragment'), ('light', 'light'), ('fragment', 'sky'), ('main', 'main')):
			if name not in F: continue
			r.stage = stage; r.ctl = False; r.memo = {}; r.rets = []
			env = r.globals(stage)
			if stage == 'light':
				for n in r.U['vary']: env[n] = r.fout.get(n, env[n]).cp(un=False, d=True)
			elif stage == 'fragment' and name == 'fragment':
				for q in ('ALPHA', 'EMISSION', 'ROUGHNESS', 'SPECULAR', 'METALLIC', 'AO'): env[q] = V(0, 1, False) if q != 'ALPHA' else V(1, 1)
			r.rets = []; r.late = r.written(F['fragment'][0][3]) if 'fragment' in F else set(); ok = r.st(F[name][0][3], env)
			if stage == 'vertex':
				for n, (ty, tok, fl) in r.U['vary'].items():
					if env.get(n, V()).un and n in r.used and n not in r.late: r.hit('init', ('var', tok), f'varying {n} is not always written in vertex()')
					elif n in env: r.vout[n] = env[n].cp(un=False)
			if name == 'fragment': r.fout = env
			for n, v in r.U['var'].items():
				if v[1] == 'out' and env.get(n, V()).un and ok: r.hit('init', ('var', F[name][0][1]), f'output {n} is not always written')

def entry_files():
	out = []
	for e in ('gdshader', 'glsl'):
		for f in glob.glob(f'{R}/**/*.{e}', recursive=True):
			if any(s in f for s in SKIP) or any(f.startswith(p) for p in PLUGGED): continue
			out.append(os.path.realpath(f))
	return sorted(set(out))
def split_stages(path):
	"""A .glsl for the drawing pipeline holds #[vertex] and #[fragment]; each is checked by itself."""
	L = lines_of(path); marks = [i for i, s in enumerate(L) if s.strip().startswith('#[')]
	if len(marks) < 2: return [None]
	return [(m, marks[k + 1] if k + 1 < len(marks) else len(L)) for k, m in enumerate(marks)]
def check(path, rep):
	todo = [{}]; seen = set(); n = 0
	for part in split_stages(path):
		full = lines_of(path)
		if part: CACHE[path] = [s if part[0] <= i < part[1] else '' for i, s in enumerate(full)]
		stage = full[part[0]].strip()[2:-1] if part else ''
		vary = set(); pre(path, {}, [], vary); combos = [{}]
		for v in sorted(vary): combos = [dict(c, **{v: x}) for c in combos for x in VARIANTS[v]]
		for c in combos:
			mac = {k: (None, lex(x, path, 0)) for k, x in c.items()}; out = []; pre(path, mac, out, set())
			p = P(out); U = p.unit(); used = {t.s for f in ('fragment', 'light') for x in U['fn'].get(f, []) for t in [x[1]]}
			r = Run(U, p.structs, rep); txt = [t.s for t in out]; r.used = {v for v in U['vary'] if txt.count(v) > 1}; r.fout = {}; r.vout = {}
			tex = [t for t in U['tex'] if not t[2]] ; tt = [t for t in U['tex'] if t[0].startswith('sampler')]
			if len(tt) > MAX_TEX: rep('samplers', path, 1, f'{len(tt)} textures')
			for i, t in enumerate(out):
				if t.s == 'fract' and [x.s for x in out[i + 1:i + 3]] == ['(', 'sin']: rep('sinhash', t.f, t.l, 'fract(sin(')
			if stage == 'vertex': r.U['fn'] = dict(r.U['fn']); 
			r.go(); n += 1
		CACHE[path] = full
	return n
def main():
	args = [a for a in sys.argv[1:] if a[0] != '-']; verbose = '-v' in sys.argv; hits = {}; bad = 0; runs = 0; used = set(); allow = {}
	for i, l in enumerate(open(os.path.join(HERE, 'shader_check.txt'), encoding='utf8') if os.path.exists(os.path.join(HERE, 'shader_check.txt')) else []):
		if l.strip() and not l.startswith('#'):
			q = [x.strip() for x in l.split(' | ')]
			if len(q) != 4 or not q[3]: print(f'FAIL shader_check.txt:{i + 1}: file | rule | code | reason'); bad += 1; continue
			allow[tuple(q[:3])] = q[3]
	files = [f for f in entry_files() if not args or any(a in f for a in args)]
	def rep(rule, f, l, what): hits.setdefault((os.path.relpath(f, R), rule, re.sub(r'\s+', ' ', what)), set()).add(l)
	for f in files:
		try: runs += check(f, rep)
		except (Bad, IndexError, KeyError, RecursionError) as x: print(f'FAIL cannot follow {os.path.relpath(f, R)}: {type(x).__name__} {x}'); bad += 1
	for (f, rule, what), ls in sorted(hits.items(), key=lambda x: (x[0][0], min(x[1]))):
		key = next((k for k in ((f, rule, what), (f, rule, '*')) if k in allow), None)
		if key: used.add(key); (print(f'known {f}:{min(ls)} {rule}: {what}   ({allow[key]})') if verbose else None); continue
		print(f'FAIL {f}:{",".join(map(str, sorted(ls)[:4]))} {rule}: {what}'); bad += 1
	if not args:
		for k in allow:
			if k not in used: print('note: no longer needed in shader_check.txt:', ' | '.join(k))
	if Run.unknown: print('note: functions not known to the check:', ', '.join(sorted(Run.unknown)))
	print(f'P992 shader check: {len(files)} shaders, {runs} variants, {len(used)} known places, {bad} to look at'); return 1 if bad else 0
if __name__ == '__main__': sys.setrecursionlimit(5000); sys.exit(main())
