#!/usr/bin/env python3
"""Regenerate the command outputs stored in examples/ (receipts, plans, guard
reports). tests/test_examples_current.py fails if they are stale.

Usage: python3 tools/render_examples.py
"""

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOBLIN = os.path.join(ROOT, "skills", "token-goblin", "scripts", "goblin.py")

# (output file, goblin arguments) -- paths relative to examples/
OUTPUTS = [
    ("01-system-prompt/receipt.txt", ["report", "01-system-prompt/original.md", "01-system-prompt/optimized.md", "--calls", "50000"]),
    ("02-chat-handoff/receipt.txt", ["report", "02-chat-handoff/conversation.md", "02-chat-handoff/summary.md"]),
    ("02-chat-handoff/ledger.txt", ["ledger", "02-chat-handoff/conversation.md"]),
    ("03-noisy-bug-report/clean-findings.txt", ["clean", "03-noisy-bug-report/original.md"]),
    ("03-noisy-bug-report/receipt.txt", ["report", "03-noisy-bug-report/original.md", "03-noisy-bug-report/cleaned.md"]),
    ("04-code-context/plan.txt", ["codemap", "../tests/fixtures/sample_repo", "--task",
                                  "Fix the login rate limiter: users are locked out too early", "--budget", "1500"]),
    ("05-caught-by-the-guard/guard-bad.txt", ["guard", "05-caught-by-the-guard/original.md", "05-caught-by-the-guard/bad-rewrite.md"]),
    ("05-caught-by-the-guard/guard-good.txt", ["guard", "05-caught-by-the-guard/original.md", "05-caught-by-the-guard/good-rewrite.md"]),
]


def render(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.run([sys.executable, GOBLIN] + args, cwd=os.path.join(ROOT, "examples"),
                          stdout=subprocess.PIPE, env=env)
    return proc.stdout.decode("utf-8").replace("\r\n", "\n")


def main():
    for out, args in OUTPUTS:
        with open(os.path.join(ROOT, "examples", out), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(render(args))
        print("wrote examples/" + out)


if __name__ == "__main__":
    main()
