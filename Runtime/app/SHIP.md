# To try on the Mac with the packaged app (nothing here is proven yet)
1. `Runtime/app/tools/make_app_mac.sh` ends with READY; `build/selftest.jpg` shows the drive, not a still.
2. `--install`: within two seconds a calm evening sky behind the icons, never black; then the drive opens. Note the seconds.
3. No Dock icon, no menu. Open it again: Sound, Pause, Quit. Escape closes.
4. Quit gives the own desktop picture back; the next start shows the last picture of the drive first.
5. Start it with a full-screen app in front: it waits, and opens when the desktop is seen.
6. Restart the Mac: it starts at login. Switched off in System Settings, it stays off.
7. Sleep and wake: right time of day, tail lamps dip once, no long freeze.
8. Second screen: same picture behind the icons; pull the plug: nothing breaks.
9. Full-screen app: load falls to about nothing; leaving it goes on.
10. Battery and Low Power Mode: lighter picture; on power it returns.
11. `kill -SEGV <pid>`: it opens itself again within about half a minute. Force Quit: it stays closed.
12. Twice `kill -SEGV`: the third start uses the light picture.
13. Put a newer app over the running one: within two minutes the new one runs.
14. Move the app to the Trash while it runs: it quits within a minute.
15. One night running: still there, memory not growing.
16. Remove: Quit, delete the app and `~/Library/Application Support/Project 992 Wallpaper`.
