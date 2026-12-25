extends RefCounted
## What stands on the desktop while the city loads and the graphics chip prepares its programs (first start: up to minutes).
## The last picture of the drive when it fits the hour, else a plain dusk sky. Drawn straight through the RenderingServer: main.gd is still
## inside _ready then, where no node would be painted. Cost: one texture read per pixel while it is up; nothing afterwards.
## The window is never made see-through: macOS counts a window at alpha 0 as covered, a covered window is not drawn, and the wait for the
## first drawn frames then never ends (the Mac's report of 25 December: six minutes, until the panel opened).
const LAST := "user://last.jpg"
const SAME_HOUR := 5400.0     # seconds of the day between the kept picture and now
const TOP := Color(0.055, 0.078, 0.125)
const MIDDLE := Color(0.16, 0.19, 0.25)
const LOW := Color(0.36, 0.31, 0.29)
var texture: ImageTexture
var alpha := 1.0
var _canvas := RID()
var _item := RID()
var _drawn := Vector3.ZERO

## Why this copy must not run where it is; "" when all is well. macOS runs a downloaded app from a hidden read-only place until it is moved.
static func trouble(exe: String) -> String:
	if "/AppTranslocation/" in exe or exe.begins_with("/Volumes/"): return "Please move Project 992 to the Applications folder first, then open it there."
	return ""

static func shipped() -> bool: return OS.has_feature("p992app")
static func is_desktop(opt: Options) -> bool:
	for k: String in ["shot", "bench", "profile", "endurance", "lab", "window"]: if opt.has(k): return false
	return Mac.present() and (OS.get_name() == "macOS" or opt.has("fake-mac"))

static func dusk(w: int, h: int) -> Image:
	var im := Image.create(w, h, false, Image.FORMAT_RGB8); var r := RandomNumberGenerator.new(); r.seed = 992
	for y in h:
		var v := float(y) / float(h - 1); var c := TOP.lerp(MIDDLE, smoothstep(0.0, 0.6, v)).lerp(LOW, smoothstep(0.45, 1.0, v))
		for x in w:
			var n := (r.randf() - 0.5) / 128.0      # breaks the steps of 8 bits, which show as bands on a large screen
			im.set_pixel(x, y, Color(c.r + n, c.g + n, c.b + n))
	return im

## The kept picture, or null when there is none, it is broken, or it shows another time of day.
static func last(second_of_day: float, path := LAST) -> Image:
	if not FileAccess.file_exists(path): return null
	var made: float = FileAccess.get_modified_time(path) + Time.get_time_zone_from_system().bias * 60.0
	var off: float = absf(fposmod(made, 86400.0) - second_of_day); off = minf(off, 86400.0 - off)
	if off > SAME_HOUR: return null
	var im := Image.new()
	return im if im.load_jpg_from_buffer(FileAccess.get_file_as_bytes(path)) == OK and im.get_width() > 64 else null

static func keep(im: Image, path := LAST) -> bool:
	if im == null or im.is_empty(): return false
	im.convert(Image.FORMAT_RGB8)
	if im.get_width() > 1920: im.resize(1920, roundi(1920.0 * im.get_height() / im.get_width()), Image.INTERPOLATE_LANCZOS)
	if im.save_jpg(path + ".new", 0.9) != OK: return false
	return DirAccess.rename_absolute(path + ".new", path) == OK

## Up at once: the window goes behind the icons and is painted before anything is loaded.
func raise(w: Window, second_of_day: float) -> void:
	Mac.ask(Mac.ACCESSORY); w.borderless = true; w.unfocusable = true; w.title = "Project 992"
	var h := Mac.window_handle(w.get_window_id()); Mac.ask(Mac.DESKTOP_WINDOW, h, 0); Mac.ask(Mac.WINDOW_ALPHA, h, 100)
	RenderingServer.set_default_clear_color(TOP)
	var im := last(second_of_day); texture = ImageTexture.create_from_image(im if im else dusk(192, 124))
	_canvas = RenderingServer.canvas_create(); _item = RenderingServer.canvas_item_create()
	RenderingServer.viewport_attach_canvas(w.get_viewport_rid(), _canvas); RenderingServer.viewport_set_canvas_stacking(w.get_viewport_rid(), _canvas, 120, 0)
	RenderingServer.canvas_item_set_parent(_item, _canvas); RenderingServer.canvas_item_set_default_texture_filter(_item, RenderingServer.CANVAS_ITEM_TEXTURE_FILTER_LINEAR)
	paint(w.size)
	for i in 2: RenderingServer.force_draw(true)      # both buffers

func paint(size: Vector2i) -> void:
	if not up() or Vector3(size.x, size.y, alpha) == _drawn: return
	_drawn = Vector3(size.x, size.y, alpha); var t := texture.get_size(); var k := maxf(size.x / t.x, size.y / t.y); var s := t * k
	RenderingServer.canvas_item_clear(_item)
	RenderingServer.canvas_item_add_texture_rect(_item, Rect2((Vector2(size) - s) * 0.5, s), texture.get_rid(), false, Color(1, 1, 1, alpha))

func up() -> bool: return _item.is_valid()
func drop() -> void:
	if not up(): return
	RenderingServer.free_rid(_item); RenderingServer.free_rid(_canvas); _item = RID(); _canvas = RID(); texture = null
func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE and _item.is_valid(): RenderingServer.free_rid(_item); RenderingServer.free_rid(_canvas)
