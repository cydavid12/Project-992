// Small GDExtension for what Godot cannot do on macOS: desktop window level, visibility, heat, power, GPU load, start at login.
// Plain C. Apple functions are looked up at run time, so it cross-builds on Linux without an Apple SDK. arm64 only: the
// objc_msgSend casts below rely on the arm64 calling convention for NSRect.
// GDScript: P992Native.query(op: int, a: int, b: int) -> float. Unknown or failed: -1.
#include "gdextension_interface.h"
#include <stdint.h>
#include <stddef.h>

enum { OP_VERSION = 0, OP_ACCESSORY = 1, OP_DESKTOP_WINDOW = 2, OP_WINDOW_VISIBLE = 3, OP_THERMAL = 4, OP_LOW_POWER = 5, OP_ON_BATTERY = 6,
	OP_FOOTPRINT_MB = 7, OP_GPU_PERCENT = 8, OP_DISPLAY_ASLEEP = 9, OP_LOGIN_STATUS = 10, OP_LOGIN_ON = 11, OP_LOGIN_OFF = 12,
	OP_ACTIVITY_BEGIN = 13, OP_ACTIVITY_END = 14, OP_SCREEN_LOCKED = 15,
	OP_WINDOW_ALPHA = 16, OP_CPU_SECONDS = 17, OP_REOPENED = 18, OP_FOCUS = 19, OP_MEMORY = 20,
	OP_WINDOW_ALPHA_NOW = 21, OP_WINDOW_LEVEL_OFF = 22, OP_WINDOW_FRONT = 23, OP_WINDOW_SHOWN = 24,
	OP_BATTERY = 25, OP_OTHERS_AUDIO = 26, OP_REDUCE_MOTION = 27 };

#ifdef __APPLE__
#if !defined(__aarch64__)
#error "arm64 only"
#endif
extern void *dlopen(const char *, int);
extern void *dlsym(void *, const char *);
#define ANY ((void *)-2) /* RTLD_DEFAULT on macOS */
typedef void *id; typedef void *SEL; typedef struct { double x, y, w, h; } Rect;
static id (*cls)(const char *); static SEL (*sel)(const char *); static void *send_;
static void *(*pool_push)(void); static void (*pool_pop)(void *);
#define MSG(R, ...) ((R (*)(id, SEL, ##__VA_ARGS__))send_)

static int ready(void) {
	if (send_) return 1;
	cls = dlsym(ANY, "objc_getClass"); sel = dlsym(ANY, "sel_registerName");
	pool_push = dlsym(ANY, "objc_autoreleasePoolPush"); pool_pop = dlsym(ANY, "objc_autoreleasePoolPop");
	if (!cls || !sel || !pool_push || !pool_pop) return 0;
	send_ = dlsym(ANY, "objc_msgSend"); return send_ != 0;
}
static void *lib(const char *path, const char *name) { void *h = dlopen(path, 1); return h ? dlsym(h, name) : 0; }
#define IOKIT "/System/Library/Frameworks/IOKit.framework/IOKit"
#define CF "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
#define CG "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"

static void *cfstr(const char *s) {
	void *(*make)(void *, const char *, uint32_t) = lib(CF, "CFStringCreateWithCString"); return make ? make(0, s, 0x08000100) : 0;
}
static void cfrelease(void *o) { void (*r)(void *) = lib(CF, "CFRelease"); if (r && o) r(o); }

static double gpu_percent(void) {
	void *(*matching)(const char *) = lib(IOKIT, "IOServiceMatching");
	int (*services)(uint32_t, void *, uint32_t *) = lib(IOKIT, "IOServiceGetMatchingServices");
	uint32_t (*next)(uint32_t) = lib(IOKIT, "IOIteratorNext");
	int (*release)(uint32_t) = lib(IOKIT, "IOObjectRelease");
	void *(*property)(uint32_t, void *, void *, uint32_t) = lib(IOKIT, "IORegistryEntryCreateCFProperty");
	const void *(*value)(void *, const void *) = lib(CF, "CFDictionaryGetValue");
	unsigned char (*number)(const void *, long, void *) = lib(CF, "CFNumberGetValue");
	if (!matching || !services || !next || !release || !property || !value || !number) return -1;
	uint32_t it = 0, e; double best = -1;
	if (services(0, matching("IOAccelerator"), &it) != 0) return -1;
	void *stats = cfstr("PerformanceStatistics"), *key = cfstr("Device Utilization %");
	while (stats && key && (e = next(it))) {
		void *d = property(e, stats, 0, 0);
		if (d) { const void *n = value(d, key); double v; if (n && number(n, 13, &v) && v > best) best = v; cfrelease(d); }
		release(e);
	}
	release(it); cfrelease(stats); cfrelease(key); return best;
}

static double session_flag(const char *name) {
	void *(*copy)(void) = lib(CG, "CGSessionCopyCurrentDictionary"); const void *(*value)(void *, const void *) = lib(CF, "CFDictionaryGetValue");
	unsigned char (*truth)(const void *) = lib(CF, "CFBooleanGetValue"); if (!copy || !value || !truth) return -1;
	void *d = copy(); if (!d) return -1; void *k = cfstr(name); const void *b = k ? value(d, k) : 0; double r = b && truth(b) ? 1 : 0; cfrelease(k); cfrelease(d); return r;
}

// How see-through macOS really shows the window; the window's own alphaValue says 1 while macOS is still fading it in. -1: unknown.
static double seen_alpha(id w) {
	void *(*list)(uint32_t, uint32_t) = lib(CG, "CGWindowListCopyWindowInfo"); long (*count)(void *) = lib(CF, "CFArrayGetCount"); void *(*at)(void *, long) = lib(CF, "CFArrayGetValueAtIndex");
	const void *(*value)(void *, const void *) = lib(CF, "CFDictionaryGetValue"); unsigned char (*number)(const void *, long, void *) = lib(CF, "CFNumberGetValue");
	int64_t n = MSG(int64_t)(w, sel("windowNumber")); if (n <= 0 || !list || !count || !at || !value || !number) return -1;
	void *all = list(8u /* only this window */, (uint32_t)n), *key = cfstr("kCGWindowAlpha"); double r = -1;
	const void *v = all && key && count(all) > 0 ? value(at(all, 0), key) : 0; if (v) number(v, 13 /* double */, &r);
	cfrelease(key); cfrelease(all); return r;
}

static double desktop_window(id w, int64_t screen) {
	int32_t (*level_for)(int32_t) = lib(CG, "CGWindowLevelForKey"); if (!w || !level_for) return -1;
	int64_t level = level_for(2); /* kCGDesktopWindowLevelKey: above the picture, below the icons */
	id screens = MSG(id)(cls("NSScreen"), sel("screens")); uint64_t n = MSG(uint64_t)(screens, sel("count"));
	if ((uint64_t)screen >= n) return -1;
	Rect f = MSG(Rect)(MSG(id, uint64_t)(screens, sel("objectAtIndex:"), (uint64_t)screen), sel("frame")), g = MSG(Rect)(w, sel("frame"));
	int moved = f.x != g.x || f.y != g.y || f.w != g.w || f.h != g.h;
	if (!moved && MSG(int64_t)(w, sel("level")) == level && MSG(unsigned char)(w, sel("isVisible"))) {
		// The fade-in of a new window can stop at its beginning (27 December: 314 s at alpha 0.0002). Such a window counts as covered, a covered
		// window is not drawn, and nothing ever moves it on. Taken down and put up again without the fade, it is there.
		if ((MSG(uint64_t)(w, sel("occlusionState")) & 2u) || MSG(double)(w, sel("alphaValue")) < 1.0) return 0;
		double seen = seen_alpha(w); if (seen < 0 || seen > 0.99) return 0;
		MSG(void, int64_t)(w, sel("setAnimationBehavior:"), 2); MSG(void, id)(w, sel("orderOut:"), 0);
		MSG(void, double)(w, sel("setAlphaValue:"), 0.99); MSG(void, double)(w, sel("setAlphaValue:"), 1.0); MSG(void)(w, sel("orderFrontRegardless")); return 1;
	}
	MSG(void, int64_t)(w, sel("setAnimationBehavior:"), 2); /* none: it does not fade or grow in */
	MSG(void, uint64_t)(w, sel("setCollectionBehavior:"), 1u | 16u | 64u | 512u); /* all Spaces, stationary, not in the window cycle, no full screen */
	MSG(void, unsigned char)(w, sel("setIgnoresMouseEvents:"), 1);
	MSG(void, unsigned char)(w, sel("setHasShadow:"), 0);
	MSG(void, unsigned char)(w, sel("setHidesOnDeactivate:"), 0);
	MSG(void, unsigned char)(w, sel("setCanHide:"), 0);
	MSG(void, unsigned char)(w, sel("setMovable:"), 0);
	MSG(void, int64_t)(w, sel("setLevel:"), level);
	if (moved) MSG(void, Rect, unsigned char)(w, sel("setFrame:display:"), f, 1);
	MSG(void)(w, sel("orderFrontRegardless"));
	return 1;
}

static double window_alpha(id w, int64_t percent) { if (!w) return -1; MSG(void, double)(w, sel("setAlphaValue:"), (double)percent / 100.0); return 1; }

// Only for the self test after a build: is the window on the desktop level (0: exactly there), and, when other windows cover it, put it in front for the test.
static double level_off(id w) { int32_t (*level_for)(int32_t) = lib(CG, "CGWindowLevelForKey"); return w && level_for ? (double)(MSG(int64_t)(w, sel("level")) - level_for(2)) : -1; }
// Godot lets a frameless window as large as the screen hide as soon as another app has the focus; nothing is drawn from then on.
static double window_front(id w) { if (!w) return -1; MSG(void, unsigned char)(w, sel("setHidesOnDeactivate:"), 0); MSG(void, int64_t)(w, sel("setLevel:"), 3); MSG(void)(w, sel("orderFrontRegardless")); return 1; }

// Focus is readable only after the person allows it. Anything else stays unknown: a wallpaper must not guess, and must not ask (that would put a dialog on the desktop).
static double focus_on(void) {
	dlopen("/System/Library/Frameworks/Intents.framework/Intents", 1);
	id c = cls("INFocusStatusCenter"); if (!c) return -1;
	id center = MSG(id)(c, sel("defaultCenter")); if (!center) return -1;
	if (MSG(int64_t)(center, sel("authorizationStatus")) != 3) return -1; /* authorized */
	id st = MSG(id)(center, sel("focusStatus")); if (!st) return -1;
	id on = MSG(id)(st, sel("isFocused")); return on ? MSG(unsigned char)(on, sel("boolValue")) != 0 : -1; /* an NSNumber, or nil */
}

// 1 normal, 2 warning, 4 critical; wallpaper.gd maps it.
static double memory_level(void) {
	int (*byname)(const char *, void *, size_t *, void *, size_t) = dlsym(ANY, "sysctlbyname");
	int level = 0; size_t n = sizeof(level);
	if (!byname || byname("kern.memorystatus_vm_pressure_level", &level, &n, 0, 0) != 0) return -1;
	return (double)level;
}

// Opening the running app again (Finder, Dock, Spotlight) starts no second copy: macOS asks the delegate instead. The answer to that
// question is put into Godot's delegate class once; every later question only counts.
static int64_t reopened;
static unsigned char on_reopen(id self, SEL op, id app, unsigned char any_visible) { (void)self; (void)op; (void)app; (void)any_visible; reopened++; return 0; }
static double take_reopened(void) {
	static int placed;
	if (!placed) {
		id d = MSG(id)(MSG(id)(cls("NSApplication"), sel("sharedApplication")), sel("delegate"));
		id (*class_of)(id) = dlsym(ANY, "object_getClass"); void *(*place)(id, SEL, void *, const char *) = dlsym(ANY, "class_replaceMethod");
		if (!d || !class_of || !place) return -1;
		place(class_of(d), sel("applicationShouldHandleReopen:hasVisibleWindows:"), (void *)on_reopen, "B@:@B"); placed = 1;
	}
	int64_t n = reopened; reopened = 0;
	if (n) MSG(void, unsigned char)(MSG(id)(cls("NSApplication"), sel("sharedApplication")), sel("activateIgnoringOtherApps:"), 1);     // the panel comes to the front
	return (double)n;
}

// Charge of the built-in battery, 0 to 100. -1: no battery, or unknown.
static double battery_percent(void) {
	void *(*info)(void) = lib(IOKIT, "IOPSCopyPowerSourcesInfo"); void *(*list)(void *) = lib(IOKIT, "IOPSCopyPowerSourcesList");
	void *(*describe)(void *, const void *) = lib(IOKIT, "IOPSGetPowerSourceDescription");
	long (*count)(void *) = lib(CF, "CFArrayGetCount"); const void *(*at)(void *, long) = lib(CF, "CFArrayGetValueAtIndex");
	const void *(*value)(void *, const void *) = lib(CF, "CFDictionaryGetValue"); unsigned char (*number)(const void *, long, void *) = lib(CF, "CFNumberGetValue");
	unsigned char (*equal)(const void *, const void *) = lib(CF, "CFEqual");
	if (!info || !list || !describe || !count || !at || !value || !number || !equal) return -1;
	void *blob = info(), *all = blob ? list(blob) : 0; double best = -1;
	void *type = cfstr("Type"), *inside = cfstr("InternalBattery"), *now = cfstr("Current Capacity"), *full = cfstr("Max Capacity");
	for (long i = 0; all && type && inside && now && full && i < count(all); i++) {
		void *d = describe(blob, at(all, i)); if (!d) continue; /* belongs to blob: not released */
		const void *t = value(d, type), *n = value(d, now), *m = value(d, full); double c = 0, f = 0;
		if (t && equal(t, inside) && n && m && number(n, 13, &c) && number(m, 13, &f) && f > 0) best = 100.0 * c / f;
	}
	cfrelease(type); cfrelease(inside); cfrelease(now); cfrelease(full); cfrelease(all); cfrelease(blob); return best;
}

// Is another app playing sound (1), or playing and recording at once, as a call does (2)? The public list of audio processes, macOS 14.2 and
// later. It says who plays, never what: no sound is read, so macOS asks for no permission. -1: older system or unknown.
#define AUDIO "/System/Library/Frameworks/CoreAudio.framework/CoreAudio"
typedef struct { uint32_t what, scope, element; } Address;
static double others_audio(void) {
	int (*size_of)(uint32_t, const Address *, uint32_t, const void *, uint32_t *) = lib(AUDIO, "AudioObjectGetPropertyDataSize");
	int (*get)(uint32_t, const Address *, uint32_t, const void *, uint32_t *, void *) = lib(AUDIO, "AudioObjectGetPropertyData"); int (*pid)(void) = dlsym(ANY, "getpid");
	if (!size_of || !get || !pid) return -1;
	Address a = { 0x70727323u /* prs# */, 0x676c6f62u /* glob */, 0 }; uint32_t ids[256] = { 0 }, n = 0; double r = 0;
	if (size_of(1, &a, 0, 0, &n) != 0) return -1;
	if (n > sizeof ids) n = sizeof ids;
	if (get(1, &a, 0, 0, &n, ids) != 0) return -1;
	for (uint32_t i = 0; i < n / 4; i++) {
		int32_t who = 0; uint32_t plays = 0, records = 0, z = 4;
		a.what = 0x70706964u /* ppid */; if (get(ids[i], &a, 0, 0, &z, &who) != 0 || who == pid()) continue;
		z = 4; a.what = 0x7069726fu /* piro */; if (get(ids[i], &a, 0, 0, &z, &plays) != 0 || !plays) continue;
		z = 4; a.what = 0x70697269u /* piri */; if (get(ids[i], &a, 0, 0, &z, &records) != 0) records = 0;
		if (records) return 2;
		r = 1;
	}
	return r;
}

static id activity;
static double run(int64_t op, int64_t a) {
	if (op == OP_VERSION) return 1;
	if (!ready()) return -1;
	id info = MSG(id)(cls("NSProcessInfo"), sel("processInfo"));
	switch (op) {
		case OP_ACCESSORY: { id app = MSG(id)(cls("NSApplication"), sel("sharedApplication")); return MSG(unsigned char, int64_t)(app, sel("setActivationPolicy:"), 1); }
		case OP_DESKTOP_WINDOW: return -1; /* two values needed: see query() */
		case OP_WINDOW_VISIBLE: return a ? ((MSG(uint64_t)((id)a, sel("occlusionState")) & 2u) != 0) : -1;
		case OP_THERMAL: return (double)MSG(int64_t)(info, sel("thermalState"));
		case OP_LOW_POWER: return MSG(unsigned char)(info, sel("isLowPowerModeEnabled"));
		case OP_ON_BATTERY: { double (*left)(void) = lib(IOKIT, "IOPSGetTimeRemainingEstimate"); return left ? left() != -2.0 : -1; } /* -2: unlimited, on mains */
		case OP_FOOTPRINT_MB: { int (*usage)(int, int, void *) = dlsym(ANY, "proc_pid_rusage"); int (*pid)(void) = dlsym(ANY, "getpid");
			uint64_t b[64] = { 0 }; return usage && pid && usage(pid(), 0, b) == 0 ? (double)b[9] / 1048576.0 : -1; } /* rusage_info_v0.ri_phys_footprint */
		case OP_CPU_SECONDS: { int (*usage)(int, void *) = dlsym(ANY, "getrusage"); int64_t b[32] = { 0 }; /* user then system: seconds, microseconds (32 bits) */
			return usage && usage(0, b) == 0 ? (double)(b[0] + b[2]) + ((int32_t)b[1] + (int32_t)b[3]) / 1e6 : -1; }
		case OP_REOPENED: return take_reopened();
		case OP_GPU_PERCENT: return gpu_percent();
		case OP_FOCUS: return focus_on();
		case OP_MEMORY: return memory_level();
		case OP_BATTERY: return battery_percent();
		case OP_OTHERS_AUDIO: return others_audio();
		case OP_REDUCE_MOTION: { id space = MSG(id)(cls("NSWorkspace"), sel("sharedWorkspace")); return space ? MSG(unsigned char)(space, sel("accessibilityDisplayShouldReduceMotion")) : -1; }
		case OP_WINDOW_ALPHA_NOW: return a ? MSG(double)((id)a, sel("alphaValue")) : -1;
		case OP_WINDOW_SHOWN: return a ? MSG(unsigned char)((id)a, sel("isVisible")) : -1;
		case OP_WINDOW_LEVEL_OFF: return level_off((id)a);
		case OP_WINDOW_FRONT: return window_front((id)a);
		case OP_DISPLAY_ASLEEP: { uint32_t (*asleep)(uint32_t) = lib(CG, "CGDisplayIsAsleep"), (*first)(void) = lib(CG, "CGMainDisplayID"); return asleep && first ? asleep(first()) : -1; }
		case OP_SCREEN_LOCKED: return session_flag("CGSSessionScreenIsLocked");
		case OP_LOGIN_STATUS: case OP_LOGIN_ON: case OP_LOGIN_OFF: {
			dlopen("/System/Library/Frameworks/ServiceManagement.framework/ServiceManagement", 1);
			id c = cls("SMAppService"); if (!c) return -1; id s = MSG(id)(c, sel("mainAppService")); if (!s) return -1;
			if (op == OP_LOGIN_ON && !MSG(unsigned char, id *)(s, sel("registerAndReturnError:"), 0)) return -1;
			if (op == OP_LOGIN_OFF && !MSG(unsigned char, id *)(s, sel("unregisterAndReturnError:"), 0)) return -1;
			return (double)MSG(int64_t)(s, sel("status")); } /* 0 off, 1 on, 2 needs approval in System Settings, 3 not found */
		case OP_ACTIVITY_BEGIN: if (!activity) { id why = cfstr("Moving desktop picture");
				activity = MSG(id, uint64_t, id)(info, sel("beginActivityWithOptions:reason:"), 0x00EFFFFFu, why); cfrelease(why); MSG(id)(activity, sel("retain")); } return 1;
		case OP_ACTIVITY_END: if (activity) { MSG(void, id)(info, sel("endActivity:"), activity); MSG(void)(activity, sel("release")); activity = 0; } return 0;
	}
	return -1;
}
static double query(int64_t op, int64_t a, int64_t b) {
	if (!ready()) return -1;
	void *p = pool_push(); double r = op == OP_DESKTOP_WINDOW ? desktop_window((id)a, b) : op == OP_WINDOW_ALPHA ? window_alpha((id)a, b) : run(op, a); pool_pop(p); return r;
}
#else // Linux: lets the registration and the GDScript side be tested. Knows nothing about a Mac.
// P992_FAKE names a file with "<op> <answer>" lines, so tests can play a Mac that sleeps, heats up or covers the desktop.
#include <stdio.h>
#include <stdlib.h>
static double query(int64_t op, int64_t a, int64_t b) {
	(void)a; static int64_t alpha = 100; if (op == OP_WINDOW_ALPHA) alpha = b;
	const char *path = getenv("P992_FAKE"); FILE *f = path ? fopen(path, "r") : 0; long k; double v, r = op == OP_VERSION ? 1 : -1;
	while (f && fscanf(f, "%ld %lf", &k, &v) == 2) if (k == op) r = v;
	if (f) fclose(f);
	if (op == OP_WINDOW_VISIBLE && alpha == 0) return 0; /* as macOS does: a window at alpha 0 counts as covered */
	if (op == OP_WINDOW_ALPHA_NOW) return alpha / 100.0;
	return r;
}
#endif

// ---- Godot side: one class, one static method -------------------------------------------------------------------------------
static GDExtensionClassLibraryPtr library;
static GDExtensionInterfaceStringNameNewWithLatin1Chars name_new;
static GDExtensionInterfaceStringNewWithUtf8Chars string_new;
static GDExtensionInterfaceClassdbRegisterExtensionClass4 class_register;
static GDExtensionInterfaceClassdbRegisterExtensionClassMethod method_register;
static GDExtensionInterfaceClassdbUnregisterExtensionClass class_unregister;
static GDExtensionInterfaceClassdbConstructObject2 object_new;
static GDExtensionInterfaceObjectSetInstance object_bind;
static GDExtensionVariantFromTypeConstructorFunc variant_from_float;
static GDExtensionTypeFromVariantConstructorFunc int_from_variant;
static uint64_t n_class, n_parent, n_method, n_op, n_a, n_b, n_empty, s_empty;
static char token;

static GDExtensionObjectPtr make(void *u, GDExtensionBool notify) { (void)u; (void)notify; GDExtensionObjectPtr o = object_new(&n_parent); object_bind(o, &n_class, &token); return o; }
static void drop(void *u, GDExtensionClassInstancePtr i) { (void)u; (void)i; }
static void on_call(void *u, GDExtensionClassInstancePtr self, const GDExtensionConstVariantPtr *args, GDExtensionInt n, GDExtensionVariantPtr ret, GDExtensionCallError *err) {
	(void)u; (void)self; int64_t v[3] = { 0, 0, 0 };
	if (n != 3) { err->error = n < 3 ? GDEXTENSION_CALL_ERROR_TOO_FEW_ARGUMENTS : GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS; err->expected = 3; return; }
	for (int i = 0; i < 3; i++) int_from_variant(&v[i], (GDExtensionVariantPtr)args[i]);
	double r = query(v[0], v[1], v[2]); variant_from_float(ret, &r); err->error = GDEXTENSION_CALL_OK;
}
static void on_ptrcall(void *u, GDExtensionClassInstancePtr self, const GDExtensionConstTypePtr *args, GDExtensionTypePtr ret) {
	(void)u; (void)self; *(double *)ret = query(*(const int64_t *)args[0], *(const int64_t *)args[1], *(const int64_t *)args[2]);
}
static GDExtensionPropertyInfo prop(GDExtensionVariantType t, void *name) { GDExtensionPropertyInfo p = { t, name, &n_empty, 0, &s_empty, 6 }; return p; }

static void initialize(void *u, GDExtensionInitializationLevel level) {
	(void)u; if (level != GDEXTENSION_INITIALIZATION_SCENE) return;
	name_new(&n_class, "P992Native", 0); name_new(&n_parent, "Object", 0); name_new(&n_method, "query", 0); name_new(&n_op, "op", 0);
	name_new(&n_a, "a", 0); name_new(&n_b, "b", 0); name_new(&n_empty, "", 0); string_new(&s_empty, "");
	static GDExtensionClassCreationInfo4 c; c.is_exposed = 1; c.create_instance_func = make; c.free_instance_func = drop;
	class_register(library, &n_class, &n_parent, &c);
	GDExtensionPropertyInfo args[3] = { prop(GDEXTENSION_VARIANT_TYPE_INT, &n_op), prop(GDEXTENSION_VARIANT_TYPE_INT, &n_a), prop(GDEXTENSION_VARIANT_TYPE_INT, &n_b) };
	GDExtensionClassMethodArgumentMetadata meta[3] = { 0, 0, 0 }; GDExtensionPropertyInfo ret = prop(GDEXTENSION_VARIANT_TYPE_FLOAT, &n_empty);
	GDExtensionClassMethodInfo m = { &n_method, 0, on_call, on_ptrcall, GDEXTENSION_METHOD_FLAG_NORMAL | GDEXTENSION_METHOD_FLAG_STATIC, 1, &ret, 0, 3, args, meta, 0, 0 };
	method_register(library, &n_class, &m);
}
static void deinitialize(void *u, GDExtensionInitializationLevel level) { (void)u; if (level == GDEXTENSION_INITIALIZATION_SCENE) class_unregister(library, &n_class); }

__attribute__((visibility("default"))) GDExtensionBool p992_init(GDExtensionInterfaceGetProcAddress get, GDExtensionClassLibraryPtr lib_, GDExtensionInitialization *out) {
	library = lib_;
	name_new = (void *)get("string_name_new_with_latin1_chars"); string_new = (void *)get("string_new_with_utf8_chars");
	class_register = (void *)get("classdb_register_extension_class4"); method_register = (void *)get("classdb_register_extension_class_method");
	class_unregister = (void *)get("classdb_unregister_extension_class"); object_new = (void *)get("classdb_construct_object2"); object_bind = (void *)get("object_set_instance");
	GDExtensionInterfaceGetVariantFromTypeConstructor from = (void *)get("get_variant_from_type_constructor");
	GDExtensionInterfaceGetVariantToTypeConstructor to = (void *)get("get_variant_to_type_constructor");
	if (!name_new || !string_new || !class_register || !method_register || !class_unregister || !object_new || !object_bind || !from || !to) return 0;
	variant_from_float = from(GDEXTENSION_VARIANT_TYPE_FLOAT); int_from_variant = to(GDEXTENSION_VARIANT_TYPE_INT);
	out->minimum_initialization_level = GDEXTENSION_INITIALIZATION_SCENE; out->initialize = initialize; out->deinitialize = deinitialize; return 1;
}
