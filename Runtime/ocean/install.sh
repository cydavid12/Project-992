#!/bin/bash
# Link the ocean into the Godot project as res://ocean (the app picks it up on its own). Remove the link to get the stand-in back.
set -e; cd "$(dirname "$0")/../app"; [ -e ocean ] || ln -s ../ocean/godot ocean; ls -d ocean
