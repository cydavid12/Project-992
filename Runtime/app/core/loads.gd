class_name Loads extends RefCounted
## One file asked for from a thread, once, and fetched once. The engine counts every request for a path: whoever asks again each second until the file is there and then fetches
## it a single time leaves the file in memory for good (every recorded actor of the street did), and a request nobody fetches is an object left at quitting.
static var _open := {}       # path -> true: asked for and not fetched

static func ask(p: String) -> void:
	if not _open.has(p) and ResourceLoader.load_threaded_request(p) == OK: _open[p] = true

static func here(p: String) -> bool: return _open.has(p) and ResourceLoader.load_threaded_get_status(p) == ResourceLoader.THREAD_LOAD_LOADED

## The file; waits when it is still on its way, reads it now when nobody has asked.
static func take(p: String) -> Resource: return ResourceLoader.load_threaded_get(p) if _open.erase(p) else load(p)

## At quitting (main.gd): what was asked for and never needed.
static func leave() -> void:
	for p: String in _open.keys(): take(p)
