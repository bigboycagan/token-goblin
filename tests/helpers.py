import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_DIR = os.path.join(ROOT, "skills", "token-goblin")
SCRIPTS = os.path.join(SKILL_DIR, "scripts")
FIXTURES = os.path.join(ROOT, "tests", "fixtures")
EXAMPLES = os.path.join(ROOT, "examples")

if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)


def fixture(*parts):
    return os.path.join(FIXTURES, *parts)


def example(*parts):
    return os.path.join(EXAMPLES, *parts)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def run_cli(*args):
    """Run goblin.py in a subprocess; return (exit_code, stdout, stderr)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.run(
        [sys.executable, os.path.join(SCRIPTS, "goblin.py")] + list(args),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=ROOT,
    )
    return (proc.returncode, proc.stdout.decode("utf-8").replace("\r\n", "\n"),
            proc.stderr.decode("utf-8").replace("\r\n", "\n"))
