# Removing Project 992 from your Mac

This takes about two minutes. Type the commands in **Terminal**. Lines that begin with `rm -rf` delete a folder for good, without the Trash: copy them exactly.

Nobody has done this on a real Mac yet. The folders in steps 1 to 4 are taken from the project's own scripts and are certain. Step 6 lists what macOS itself may create; that part is **OPEN** until someone has looked.

## 1. Quit the wallpaper and switch off the login item

1. Click **992** in the menu bar, open **Settings**, switch **Open at login** off.
2. Click **992** again and choose **Quit**.

If the app is already gone: open System Settings, General, Login Items, and remove **Project 992** from the list if it is there.

## 2. Remove the app

In the project folder:

```
MacApp/build.sh --uninstall
```

or, from anywhere:

```
rm -rf ~/Applications/"Project 992.app"
rm -rf ~/Library/"Screen Savers"/"Project 992.saver"
```

## 3. Remove the films and settings

This is the large part (all finished films, and the file with your settings).

```
rm -rf ~/Library/"Application Support"/Project992
```

## 4. Remove the project folder

It holds the downloads, the frames in work and the build files (`cache/`, `.build/`, `MacApp/.build/`), which can be tens of GB. Drag the whole project folder to the Trash and empty the Trash. If you stopped a film in the middle, its frames are in there too.

## 5. Blender and the command line tools (only if you do not use them otherwise)

- Blender: drag **Blender** from Applications to the Trash. Its own settings: `rm -rf ~/Library/"Application Support"/Blender`
- Apple's command line tools are used by many other programs. Leave them, or remove them with `sudo rm -rf /Library/Developer/CommandLineTools` (asks for your password).

## 6. What macOS may have stored by itself (OPEN)

macOS can keep small files for any app. The project does not create these and nobody has checked which of them appear. Removing them is safe:

```
rm -rf ~/Library/Caches/local.project992.wallpaper
rm -rf ~/Library/HTTPStorages/local.project992.wallpaper
rm -rf ~/Library/"Saved Application State"/local.project992.wallpaper.savedState
rm -f  ~/Library/Preferences/local.project992.wallpaper.plist
```

Building the app can also leave files in `~/Library/Caches/org.swift.swiftpm` and `~/Library/org.swift.swiftpm`. They belong to Apple's build tool and are shared with any other Swift project; remove them only if you have none.

## 7. Check that nothing is left

```
ls -d ~/Applications/"Project 992.app" ~/Library/"Screen Savers"/"Project 992.saver" ~/Library/"Application Support"/Project992 ~/Library/Caches/local.project992.wallpaper ~/Library/HTTPStorages/local.project992.wallpaper ~/Library/"Saved Application State"/local.project992.wallpaper.savedState ~/Library/Preferences/local.project992.wallpaper.plist 2>/dev/null
```

It should print nothing. Every line it prints is a folder or file that is still there.

To look for anything this list missed:

```
find ~/Library -iname "*project992*" 2>/dev/null
```

If that prints something not named above, it is a gap in this guide: please report it.

## What is not touched

The desktop picture you had before comes back by itself when the app quits, because the app never changes the system wallpaper setting; it draws its own window behind the icons. (OPEN: not yet seen on a Mac.) No system setting, no other app and no file outside the folders above is changed by the project.
