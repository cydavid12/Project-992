"""Writes the result file of Tools/final_run.sh from what the run left behind. Called by final_run.sh, not by hand.

python3 Tools/validate_report.py WORK_DIR RESULT.md     WORK_DIR holds items.tsv, logs/<id>.log and validation.json
Only what a log or a count shows is written. An item is pass, fail or not-run-here; nothing is rounded up.
"""
import json
import os
import platform
import re
import subprocess
import sys

import validate as V

# Things only the Mac can show. Nobody has observed any of them: each stays OPEN until the owner has done it and written the result.
MAC_ITEMS = [
    ("mac-build", "The app compiles, is signed and starts", "MacApp/build.sh --open", "A 992 symbol appears in the menu bar. No error is printed."),
    ("mac-swift-tests", "Swift tests on the Mac", "swift test && swift test --package-path MacApp", "Both end with 0 failures."),
    ("mac-timing", "Three real frames on the graphics chip, with time and memory", "Tools/setup-mac.sh --check",
     "It prints seconds per frame, peak memory under 9 GB and an estimate in hours."),
    ("mac-render", "All places render, encode (VideoToolbox) and install", "Tools/render_mac.sh",
     "The last line names no failed place. Tools/render_mac.sh status shows every clip finished."),
    ("mac-interpolation", "Frames made between rendered frames look right", "open cache/render/<place>/interpolation-check.png",
     "No doubled wheels, rain or reflections. Otherwise set \"interpolate\": False for that place."),
    ("mac-session", "Ten minutes of the running wallpaper", "open ~/Applications/Project\\ 992.app",
     "Smooth motion, loop seam not visible, wheels turn the right way, plate reads RXK 723, sound follows the car. No test clock or frame "
     "counter exists in the app, so this is judged by eye."),
    ("mac-tunnel", "Change of place through the tunnel", "992 menu: Next", "Departure, dark join, arrival; no jump and no black frame apart from the join."),
    ("mac-sleep", "Sleep and wake", "close the lid for a minute, open it", "The picture returns at the place the clock gives, without replaying."),
    ("mac-displays", "Second display and other screen shapes", "connect a display; Settings: Show on all displays", "Never stretched; the car stays in the picture."),
    ("mac-power", "Battery, Low Power Mode and heat", "unplug; switch on Low Power Mode", "It pauses or does less as the settings say."),
    ("mac-login", "Open at login", "Settings: Open at login, then log out and in", "It starts by itself; switching it off removes the login item."),
    ("mac-offline", "Works with the network off", "switch off Wi-Fi, start the app", "Everything plays. The app never asks for the network."),
    ("mac-remove", "Removal leaves nothing behind", "the steps in Handoff/REMOVE.md", "The check at the end of that file prints nothing."),
]


def evidence(log, failed=False):
    """The line of a log that states its own outcome, word for word."""
    try:
        with open(log, encoding="utf-8", errors="replace") as f:
            lines = [x.strip() for x in f.read().splitlines() if x.strip()]
    except OSError:
        return "no log"
    if failed:
        bad = [x for x in lines if re.search(r"^failed: |SOME FAILED|\d+ FAILED", x)] or \
              [x for x in lines if re.search(r"error:|: failed|✘|^FAIL|Error\b|FAILED", x)]
        if bad:
            return bad[-1][:160]
    for pattern in (r"Executed \d+ tests?, with \d+ failures?", r"^\[\d+/\d+\] Testing ", r"^Ran \d+ tests? in", r"^(OK|FAILED)\b",
                    r"ALL PASSED|SOME FAILED|ALL CHECKS PASSED|\d+ FAILED", r"\d+ of \d+ checks pass", r"error:"):
        hits = [x for x in lines if re.search(pattern, x)]
        if hits:
            last = hits[-1][:160]
            m = re.match(r"\[(\d+)/(\d+)\] Testing ", last)
            return f"{m.group(1)} of {m.group(2)} tests were run; last line: {last}" if m else last
    return lines[-1][:160] if lines else "empty log"


def version(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return (out.stdout or out.stderr).strip().splitlines()[0][:70]
    except (OSError, subprocess.SubprocessError, IndexError):
        return "not found"


def main(work, result):
    rehearsal = os.environ.get("P992_REHEARSAL") == "1"
    items = []
    with open(os.path.join(work, "items.tsv"), encoding="utf-8") as f:
        for line in f:
            ident, res, seconds, title, note = (line.rstrip("\n").split("\t") + [""] * 5)[:5]
            items.append((ident, res, int(seconds), title, note))
    order = {"swift-core": 0, "swift-app": 1}
    items.sort(key=lambda r: (order.get(r[0], 2), ))
    n = {k: sum(1 for r in items if r[1] == k) for k in ("pass", "fail", "not-run-here")}
    out = ["# Project 992: " + ("REHEARSAL result (does not count as the final run)" if rehearsal else "result of the single final run"), ""]
    out += [f"Started {os.environ.get('P992_STARTED', '?')}, took {int(os.environ.get('P992_SECONDS', 0)) // 60} min "
            f"{int(os.environ.get('P992_SECONDS', 0)) % 60} s. Commit {V.commit()}.",
            f"Machine: {platform.system()} {platform.machine()}, {os.cpu_count()} cores. Swift: "
            f"{version(['swift', '--version']) if not os.path.exists('/opt/swift/usr/bin/swift') else version(['/opt/swift/usr/bin/swift', '--version'])}. "
            f"Python: {platform.python_version()}. Blender: {version([os.environ.get('BLENDER', 'blender'), '--version'])}.", "",
            f"**{n['pass']} pass, {n['fail']} fail, {n['not-run-here']} not-run-here, {len(MAC_ITEMS)} for the owner to run on the Mac (all OPEN).**", "",
            "This file is written by `Tools/final_run.sh` from the logs. Nothing was retried. `pass` means the command ended without error on this "
            "machine; it says nothing about how the pictures look or how the app behaves on a Mac.", "",
            "## Run here", "", "|Item|Result|Time|What its log says|", "|---|---|---|---|"]
    for ident, res, seconds, title, note in items:
        said = note if res == "not-run-here" else evidence(os.path.join(work, "logs", ident + ".log"), res == "fail") + (f" ({note})" if note else "")
        out.append(f"|{title} (`{ident}`)|**{res}**|{seconds} s|{said.replace('|', '/')}|")
    out += ["", "Logs: `cache/final/logs/<item>.log` on the machine that ran this (not in git)."]

    try:
        with open(os.path.join(work, "validation.json"), encoding="utf-8") as f:
            val = json.load(f)
    except (OSError, ValueError):
        val = None
    out += ["", "## Validators, check by check", ""]
    if val is None:
        out.append("The validators left no findings file: see the `validators` item above.")
    else:
        out += ["|Check|Result|Fail|Open|", "|---|---|---|---|"]
        out += [f"|{c['title']} (`{c['id']}`)|**{c['status']}**|{c['fail']}|{c['open']}|" for c in val["checks"]]
        for level, head in (("FAIL", "### Failures"), ("OPEN", "### Open: not built or not decided")):
            rows = [(c["id"], f) for c in val["checks"] for f in c["findings"] if f["level"] == level]
            if rows:
                out += ["", head, ""] + [f"- `{i}` {f['where']}: {f['what']}" for i, f in rows[:120]]
                if len(rows) > 120:
                    out.append(f"- ... and {len(rows) - 120} more: `python3 Tools/validate.py --all`")
    out += ["", "## For the owner to run on the Mac", "",
            "None of these has been observed by anyone. Each is OPEN until you have done it. Write pass or fail and the date in the last column.", "",
            "|Item|What to type or do|What you should see|Result|", "|---|---|---|---|"]
    out += [f"|{title} (`{ident}`)|`{cmd}`|{see}|OPEN|" for ident, title, cmd, see in MAC_ITEMS]
    out.append("")
    os.makedirs(os.path.dirname(result), exist_ok=True)
    with open(result, "x" if not rehearsal else "w", encoding="utf-8") as f:      # "x": the final record is never overwritten
        f.write("\n".join(out))
    print(f"{n['pass']} pass, {n['fail']} fail, {n['not-run-here']} not-run-here")


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
