class_name Mac extends RefCounted
## The native helper (native/p992_native.c). Every answer is -1 where it is missing or fails; callers must treat that as unknown.
enum { VERSION, ACCESSORY, DESKTOP_WINDOW, WINDOW_VISIBLE, THERMAL, LOW_POWER, ON_BATTERY, FOOTPRINT_MB, GPU_PERCENT, DISPLAY_ASLEEP,
	LOGIN_STATUS, LOGIN_ON, LOGIN_OFF, ACTIVITY_BEGIN, ACTIVITY_END, SCREEN_LOCKED,
	WINDOW_ALPHA, CPU_SECONDS, REOPENED, FOCUS, MEMORY,
	WINDOW_ALPHA_NOW, WINDOW_LEVEL_OFF, WINDOW_FRONT, WINDOW_SHOWN,
	BATTERY, OTHERS_AUDIO, REDUCE_MOTION }
static func present() -> bool: return ClassDB.class_exists("P992Native")
static func ask(op: int, a := 0, b := 0) -> float:
	return ClassDB.class_call_static("P992Native", "query", op, a, b) if present() else -1.0
## A test window as large as the screen: in front, and it stays when another app takes the focus.
static func keep_shown(w: Window) -> void: ask(WINDOW_FRONT, window_handle(w.get_window_id()))
static func window_handle(id: int) -> int: return DisplayServer.window_get_native_handle(DisplayServer.WINDOW_HANDLE, id)
