#!/usr/bin/env python3
"""Byte accounting for Project 992 on this machine.

The project may never use more than 100,000,000,000 bytes, counting sources, work files, the app, installed packs,
caches, partial output, old versions and pending reservations. Every batch calls `reserve` before it writes anything.

    python3 Tools/storage_ledger.py report          what is on disk now, by folder
    python3 Tools/storage_ledger.py count PATH      also count another folder (kept for later runs)
"""
import argparse
import fcntl
import glob
import os
import shutil
import sys
import time
import uuid

from pack_common import PROJECT, Blocked, PrepError, human, inside, read_json_or, support_dir, write_json

CAP_BYTES = 100_000_000_000
STEADY_TARGET_BYTES = 80_000_000_000
SAFETY_BYTES = 5_000_000_000      # the brief's unallocated margin; also kept free on the disk itself
LOCATION_MEDIA_BYTES = 5_000_000_000
ROUTE_MEDIA_BYTES = 50_000_000_000


def default_roots(media_root=None):
    home = os.path.expanduser("~")
    roots = [PROJECT, support_dir()]
    if media_root:
        roots.append(media_root)
    if sys.platform == "darwin":
        for pattern in ("Library/Caches/Project992*", "Library/Caches/*project992*",
                        "Library/Developer/Xcode/DerivedData/Project992*", "Library/Developer/Xcode/DerivedData/P992*",
                        "Library/Developer/Xcode/DerivedData/project-992*",
                        "Applications/Project*992.app"):
            roots += glob.glob(os.path.join(home, pattern))
        roots += glob.glob("/Applications/Project*992.app")
    return roots


def measure(roots):
    """Return {root: bytes}. Files are counted at the larger of their length and allocated blocks.

    Hard links count once because sharing is certain. APFS clones count in full because sharing cannot be proven.
    Links that lead outside the counted folders are followed, so moved storage is still counted.
    """
    seen, done, sizes = set(), [], {}
    queue = []
    for r in roots:
        real = os.path.realpath(r)
        if os.path.lexists(real) and real not in queue:
            queue.append(real)
    queue.sort(key=len)

    def add(st):
        key = (st.st_dev, st.st_ino)
        if key in seen:
            return 0
        seen.add(key)
        return max(st.st_size, st.st_blocks * 512)

    while queue:
        root = queue.pop(0)
        if any(inside(root, d) for d in done):
            continue
        total, stack, linked = 0, [root], []
        while stack:
            path = stack.pop()
            try:
                st = os.lstat(path)
                total += add(st)
                if os.path.islink(path):
                    target = os.path.realpath(path)
                    if os.path.exists(target) and not inside(target, root):
                        linked.append(target)
                elif os.path.isdir(path):
                    with os.scandir(path) as it:
                        stack += [e.path for e in it]
            except FileNotFoundError:
                continue  # another part of the project removed a temporary file while we counted
            except PermissionError as e:
                raise PrepError(f"cannot count {path}: {e.strerror}. The space limit cannot be proven, so nothing runs.") from e
        sizes[root] = total
        done.append(root)
        queue += [t for t in linked if not any(inside(t, d) for d in done)]
    return sizes


class WriterLock:
    """One media writer at a time.

    Renderer and encoder inherit the descriptor, so the lock outlives a killed parent until they have stopped too.
    """

    def __init__(self, state_dir):
        self.path = os.path.join(state_dir, "writer.lock")
        self.file = None

    def __enter__(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.file = open(self.path, "a+")
        try:
            fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.file.seek(0)
            who = self.file.read().strip() or "unknown"
            self.file.close()
            self.file = None
            raise Blocked(f"another preparation run is still writing (process {who}). Wait for it, then run this again.") from None
        self.file.truncate(0)
        self.file.write(str(os.getpid()))
        self.file.flush()
        return self

    @property
    def fd(self):
        return self.file.fileno()

    def __exit__(self, *exc):
        self.file.close()  # releases once inherited copies are closed as well
        self.file = None


class Ledger:
    """Reservations live in ledger.json. Change them only while holding WriterLock."""

    def __init__(self, state_dir, media_root, cap=CAP_BYTES, safety=SAFETY_BYTES):
        if cap > CAP_BYTES:
            raise PrepError(f"the project limit is {CAP_BYTES:,} bytes and cannot be raised")
        self.path = os.path.join(state_dir, "ledger.json")
        self.media_root, self.cap, self.safety = media_root, cap, safety

    def load(self):
        d = read_json_or(self.path, {"version": 1, "extraRoots": [], "reservations": {}, "highWaterBytes": 0})
        if d.get("version") != 1:
            raise PrepError(f"unsupported ledger version in {self.path}")
        return d

    def sizes(self, d=None):
        d = d or self.load()
        return measure(default_roots(self.media_root) + d["extraRoots"])

    def usage(self):
        d = self.load()
        total = sum(self.sizes(d).values())
        if total > d["highWaterBytes"]:
            d["highWaterBytes"] = total
            write_json(self.path, d)
        return total

    def add_root(self, path):
        path = os.path.realpath(os.path.expanduser(path))
        if not os.path.exists(path):
            raise PrepError(f"no such folder: {path}")
        d = self.load()
        if path not in d["extraRoots"]:
            d["extraRoots"].append(path)
            write_json(self.path, d)

    def clear_stale(self):
        """The caller holds the writer lock, so any reservation left here belongs to a run that ended."""
        d = self.load()
        if d["reservations"]:
            d["reservations"] = {}
            write_json(self.path, d)

    def available(self, volumes):
        """Bytes one batch may add now, given the cap and the free space of every volume it writes to."""
        d = self.load()
        pending = sum(r["bytes"] for r in d["reservations"].values())
        room = self.cap - self.safety - pending - self.usage()
        for v in volumes:
            room = min(room, shutil.disk_usage(v).free - self.safety - pending)
        return room

    def reserve(self, need, purpose, volumes):
        room = self.available(volumes)
        if need > room:
            raise Blocked(f"{purpose} needs {need:,} bytes of peak space and {max(room, 0):,} are available "
                          f"inside the {self.cap:,}-byte limit and the free disk space.")
        rid = uuid.uuid4().hex
        d = self.load()
        d["reservations"][rid] = {"bytes": need, "purpose": purpose, "pid": os.getpid(), "started": int(time.time()),
                                  "usageAtStart": self.usage()}
        write_json(self.path, d)
        return rid

    def check(self, rid, volumes):
        """Stop a batch that grew past its reservation or whose surroundings used up the margin."""
        r = self.load()["reservations"][rid]
        used = self.usage()
        if used > r["usageAtStart"] + r["bytes"]:
            raise Blocked(f"project files grew by more than the {r['bytes']:,} bytes reserved for this batch; stopped, finished work kept")
        if used > self.cap - self.safety:
            raise Blocked(f"the project now uses {used:,} bytes, inside the {self.safety:,}-byte safety margin; stopped")
        for v in volumes:
            if shutil.disk_usage(v).free < self.safety:
                raise Blocked("free disk space fell below the safety margin; stopped with finished work kept")

    def release(self, rid):
        d = self.load()
        if d["reservations"].pop(rid, None) is not None:
            write_json(self.path, d)


def existing_parent(path):
    path = os.path.abspath(path)
    while not os.path.exists(path):
        path = os.path.dirname(path)
    return path


def report(ledger):
    d, sizes = ledger.load(), ledger.sizes()
    total = sum(sizes.values())
    lines = [f"{n:>16,}  {root}" for root, n in sorted(sizes.items(), key=lambda x: -x[1])]
    lines += [f"{total:>16,}  used now ({human(total)})",
              f"{sum(r['bytes'] for r in d['reservations'].values()):>16,}  reserved by a running batch",
              f"{ledger.cap - total:>16,}  left below the {ledger.cap:,}-byte limit",
              f"{shutil.disk_usage(existing_parent(ledger.media_root)).free:>16,}  free on the disk",
              f"{max(d['highWaterBytes'], total):>16,}  highest use recorded"]
    if total > STEADY_TARGET_BYTES:
        lines.append(f"Above the {STEADY_TARGET_BYTES:,}-byte steady target.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--media-root", default=os.path.join(support_dir(), "Packs"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("report")
    sub.add_parser("count").add_argument("path")
    a = ap.parse_args()
    state = os.path.join(support_dir(), "Work", "state")
    ledger = Ledger(state, a.media_root)
    if a.cmd == "count":
        with WriterLock(state):
            ledger.add_root(a.path)
    print(report(ledger))


if __name__ == "__main__":
    try:
        main()
    except PrepError as e:
        sys.exit(str(e))
