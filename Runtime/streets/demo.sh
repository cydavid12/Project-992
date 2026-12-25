#!/bin/bash
# Rebuild furniture and the Miami bench after a change
cd "$(dirname "$0")"; C=../../cache/streets; python3 furniture.py > /dev/null; cp furniture.json signs.json godot/streets/gen/; cp $C/furniture/*.glb godot/streets/gen/furniture/; python3 demo_miami.py | tail -1
