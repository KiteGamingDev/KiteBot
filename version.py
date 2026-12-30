# KiteBot (c) 2026 KiteGaming_Dev. See LICENSE.
"""Reads __version__ from every script. The highest one is the main version."""
import re
from pathlib import Path

__version__ = "1.1"


def read():
    found = {}
    for path in sorted(Path(__file__).parent.glob("*.py")):
        m = re.search(r'^__version__ = "([\d.]+)"', path.read_text(encoding="utf-8"), re.M)
        if m:
            found[path.name] = m.group(1)
    return found


def number(text):  # so 1.10 counts as newer than 1.9
    return tuple(int(x) for x in text.split("."))


FILES = read()  # read at startup, so it matches the code that is running
VERSION = max(FILES.values(), key=number)


def report():
    others = [f"- {name}: {v}" for name, v in FILES.items() if number(v) != number(VERSION)]
    if not others:
        return f"KiteBot version {VERSION} (all files match)"
    return f"KiteBot version {VERSION}\nFiles on other versions:\n" + "\n".join(others)
