# First start — cost and what a Mac must still prove

The compile wait is a still, not the scene: one RGB texture, linear filter, one canvas pass, two triangles, one texture read per pixel. No shader. Built at 160 px wide on the CPU, then scaled. Freed when the intro opens (about 4 s after the shaders are ready, show ends at 7 s). While it is up the clear colour is the same sky, so a missed frame is not black.

Switch off the still: `--no-calm` (hidden window, black cover, as before).
Switch off the safe light: `--no-safe`. Force it: `--safe`. Or delete ~/Library/Application Support/Project 992/boot.txt. Two unfinished starts set the battery preset and pin Automatic at that floor until a start stays up 8 s. A clean quit is not an extra crash. `--preset` still wins over the safe light.

## Try on one Mac (never tried here)
1. Unzip, move to Applications. Do not turn off Gatekeeper or SIP.
2. First open: cannot check the app, Done, then Privacy & Security, Open Anyway, Open. If missing: Control-click, Open, Open.
3. Within a second, a calm sky, sea and road. Not a black or frozen window. Then the drive fades in.
4. No Dock icon, no menu. Second open: Sound, Pause, Quit. Escape closes it.
5. Quit restores the desktop picture. Login stays as set.
6. After a Mac restart it starts at login. Allow it if asked. Turning it off in System Settings stays off.
7. Sleep and wake: the right time of day, a short tail-lamp dip, no long freeze.
8. A second screen shows the same picture behind the icons.
9. A full-screen app pauses the drive; leaving it resumes.
10. Battery and Low Power Mode use the lighter picture; plugged in and cool, it returns.
11. Warm reduces, critical heat pauses, cool resumes.
12. Focus, if already allowed, quiets the drive. No permission dialog appears by itself.
13. A memory warning reduces; critical pauses. A healthy Mac does not drop quality.
14. Kill it twice: the next start stays on the light picture. A start of about ten seconds clears that.
15. Delete or garble boot.txt: next start is normal. Garble settings.cfg: defaults, not a crash.
16. Replace with a newer build. Open Anyway may be needed again. A vanished login item comes back. Off stays off.
17. Remove: Login Items off, Quit, delete the app and ~/Library/Application Support/Project 992.

## Not checked
Never ran on a Mac, so none of the list above. The boot splash can still be black for a moment (project.godot). If the road graph and the drive disagree, main.gd still quits before this still exists. Other places' path files stay inside the .pck. The engine binary is not scanned for paths. The copy of SIZES.txt inside the zip is written before zip_bytes; build/SIZES.txt has that line. Occlusion, SMAppService, Focus privacy, the memory sysctl and Metal shader time are unproven.
