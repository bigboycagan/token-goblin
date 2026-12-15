#!/usr/bin/env python3
"""TokenGoblin command-line entry point.

    python3 goblin.py <command> [options]

Commands:
    estimate   Estimate (or measure) tokens before sending
    clean      Find token waste: filler, duplicates, log spam, blobs, noise
    dupes      Find repeated, near-repeated and CONFLICTING instructions
    guard      Verify an optimized text kept every constraint and exact value
    report     Before/after savings receipt with the guard verdict
    ledger     Extract must-keep facts before summarizing; --check a summary
    codemap    Pick the minimal code context for a task within a token budget
    version    Print the version

Run `python3 goblin.py <command> --help` for options. Standard library only.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tg_common import VERSION  # noqa: E402

COMMANDS = {
    "estimate": "tg_estimate",
    "clean": "tg_clean",
    "dupes": "tg_dupes",
    "guard": "tg_guard",
    "report": "tg_report",
    "ledger": "tg_ledger",
    "codemap": "tg_codemap",
}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    if argv[0] in ("version", "--version", "-V"):
        print("TokenGoblin {}".format(VERSION))
        return 0
    cmd = argv[0]
    if cmd not in COMMANDS:
        print("Unknown command: {}\n".format(cmd), file=sys.stderr)
        print(__doc__, file=sys.stderr)
        return 2
    module = __import__(COMMANDS[cmd])
    # Keep output readable on Windows consoles and pipes.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    return int(module.main(argv[1:]) or 0)


if __name__ == "__main__":
    sys.exit(main())
