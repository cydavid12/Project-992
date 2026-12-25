extends SceneTree
## Writes the engine's licence and those of the libraries inside it (needed in every copy we hand over).
func _init() -> void:
	var f := FileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.WRITE); f.store_string("This app uses the Godot Engine, https://godotengine.org\n\n" + Engine.get_license_text() + "\n\nThird-party components\n")
	for c: Dictionary in Engine.get_copyright_info():
		f.store_string("\n" + c.name + "\n")
		for p: Dictionary in c.parts: f.store_string("  " + "; ".join(p.copyright) + " (" + p.license + ")\n")
	var l := Engine.get_license_info()
	for k: String in l: f.store_string("\n---- " + k + "\n" + l[k] + "\n")
	f.close(); quit()
