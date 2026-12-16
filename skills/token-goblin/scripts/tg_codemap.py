#!/usr/bin/env python3
"""TokenGoblin Treasure Map: pick only the code Claude needs.

Scans a repository, ranks files by relevance to a task description, and packs
a context plan into a token budget:

  FULL     files to include in full (most relevant, affordable)
  OUTLINE  files to include as an outline (imports + signatures only)
  MENTION  relevant files listed by path only (Claude can ask for them)
  (skipped) everything else, plus ignored/binary/generated files

Ranking uses the task's keywords against file paths, defined symbols and
content, plus a boost for files imported by the top matches. It is a
heuristic, not semantic search; review the plan before sending.

Usage:
    python3 tg_codemap.py ./repo --task "fix the login rate limiter" --budget 20000
    python3 tg_codemap.py ./repo --task "..." --emit > context.md   # paste-ready bundle
    python3 tg_codemap.py ./repo --task "..." --json
"""

import argparse
import fnmatch
import math
import os
import re
import sys
from typing import Dict, List, Optional, Tuple

from tg_common import STOPWORDS, emit_json, split_identifier, stem
from tg_estimate import tokens as est_tokens

IGNORED_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", "vendor", "dist", "build",
    "out", "target", ".next", ".nuxt", ".svelte-kit", ".turbo", ".cache", "coverage",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".venv", "venv",
    "env", ".idea", ".vscode", ".gradle", "Pods", "DerivedData", ".terraform", "site-packages",
}
IGNORED_FILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Pipfile.lock",
    "Cargo.lock", "composer.lock", "Gemfile.lock", "go.sum", ".DS_Store", "uv.lock", "bun.lockb",
}
BINARY_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".tiff", ".svgz", ".pdf", ".zip",
    ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".jar", ".war", ".class", ".so", ".dylib",
    ".dll", ".exe", ".bin", ".o", ".a", ".pyc", ".pyo", ".woff", ".woff2", ".ttf", ".otf",
    ".eot", ".mp3", ".mp4", ".mov", ".avi", ".wav", ".flac", ".ogg", ".webm", ".sqlite",
    ".db", ".parquet", ".pkl", ".npy", ".npz", ".pt", ".onnx", ".h5", ".lockb",
}
MAX_FILE_BYTES = 1_000_000

_SIG_PATTERNS = {
    "py": re.compile(r"^\s*(?:@\w|(?:async\s+)?def\s|class\s|import\s|from\s+\S+\s+import\s)"),
    "js": re.compile(
        r"^\s*(?:import\s|export\s|(?:async\s+)?function\b|class\s|interface\s|type\s+\w+\s*=|enum\s|"
        r"(?:const|let|var)\s+\w+\s*=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>|module\.exports|"
        r"(?:public|private|protected|static|async)\s+\w+\s*\()"),
    "go": re.compile(r"^(?:func\s|type\s|import\s|package\s|const\s|var\s)"),
    "rs": re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:fn|struct|enum|trait|impl|mod|use|type|const)\b"),
    "java": re.compile(r"^\s*(?:import\s|package\s|(?:public|private|protected|static|final|abstract|override|suspend|internal|\s)*"
                       r"(?:class|interface|enum|record|fun|void|[\w<>\[\],]+\s+\w+\s*\())"),
    "rb": re.compile(r"^\s*(?:def\s|class\s|module\s|require\b)"),
    "php": re.compile(r"^\s*(?:use\s|namespace\s|(?:abstract\s+|final\s+)?class\s|interface\s|trait\s|"
                      r"(?:public|private|protected|static|\s)*function\s)"),
    "c": re.compile(r"^(?:#include|#define|typedef|struct\s|class\s|namespace\s|template\s*<|"
                    r"[\w:*&<>\s]+\s+[\w:~]+\s*\([^;]*\)\s*(?:const)?\s*\{?\s*$)"),
    "md": re.compile(r"^#{1,4}\s"),
    "sql": re.compile(r"^\s*(?:create|alter)\s", re.I),
}
_EXT_LANG = {
    ".py": "py", ".pyi": "py", ".js": "js", ".jsx": "js", ".ts": "js", ".tsx": "js", ".mjs": "js",
    ".cjs": "js", ".vue": "js", ".svelte": "js", ".go": "go", ".rs": "rs", ".java": "java",
    ".kt": "java", ".kts": "java", ".scala": "java", ".cs": "java", ".swift": "java",
    ".dart": "java", ".rb": "rb", ".php": "php", ".c": "c", ".h": "c", ".cc": "c", ".cpp": "c",
    ".hpp": "c", ".md": "md", ".mdx": "md", ".rst": "md", ".sql": "sql",
}
_IMPORT_RES = [
    re.compile(r"^\s*from\s+([\w.]+)\s+import", re.M),
    re.compile(r"^\s*import\s+([\w.]+)", re.M),
    re.compile(r"""(?:import|export)\s[^'"]*?from\s+['"]([^'"]+)['"]"""),
    re.compile(r"""require\(\s*['"]([^'"]+)['"]\s*\)"""),
    re.compile(r"""^\s*import\s+['"]([^'"]+)['"]""", re.M),
    re.compile(r"""#include\s+"([^"]+)\""""),
]


def _load_ignore(root: str) -> List[str]:
    patterns: List[str] = []
    for name in (".gitignore", ".goblinignore", ".claudeignore"):
        path = os.path.join(root, name)
        if os.path.isfile(path):
            with open(path, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    line = line.strip()
                    if line and not line.startswith("#") and not line.startswith("!"):
                        patterns.append(line)
    return patterns


def _ignored(rel: str, is_dir: bool, patterns: List[str]) -> bool:
    base = os.path.basename(rel)
    for pat in patterns:
        dir_only = pat.endswith("/")
        p = pat.rstrip("/").lstrip("/")
        if dir_only and not is_dir:
            # a file inside an ignored dir is handled when walking the dir
            continue
        if "/" in p:
            if fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(rel, p + "/*"):
                return True
        elif fnmatch.fnmatch(base, p):
            return True
    return False


def _is_probably_text(path: str) -> bool:
    try:
        with open(path, "rb") as fh:
            chunk = fh.read(4096)
    except OSError:
        return False
    return b"\0" not in chunk


def task_terms(task: str) -> List[str]:
    terms = []
    for raw in re.findall(r"[A-Za-z_][A-Za-z0-9_\-./]*", task):
        pieces = [raw] + split_identifier(raw)
        for piece in pieces:
            w = piece.lower().strip("./-_")
            if len(w) < 3 or w in STOPWORDS or w in {"fix", "bug", "add", "code", "file", "files",
                                                      "change", "update", "make", "implement", "issue"}:
                continue
            s = stem(w)
            if s not in terms:
                terms.append(s)
    return terms


def outline(text: str, ext: str, max_lines: int = 120) -> str:
    lang = _EXT_LANG.get(ext)
    rx = _SIG_PATTERNS.get(lang) if lang else None
    out = []
    for line in text.splitlines():
        if rx is not None:
            if rx.search(line):
                out.append(line.rstrip().rstrip("{").rstrip() if lang != "md" else line.rstrip())
        elif re.match(r"^\s*(def|class|function|fn|func|interface|struct)\b", line):
            out.append(line.rstrip())
        if len(out) >= max_lines:
            out.append("... (outline truncated)")
            break
    if not out:
        out = text.splitlines()[:10] + (["..."] if len(text.splitlines()) > 10 else [])
    return "\n".join(out)


def _scan(root: str, include_tests: bool) -> Tuple[List[Dict], Dict[str, int]]:
    patterns = _load_ignore(root)
    files: List[Dict] = []
    skipped = {"ignored_dir": 0, "ignored_pattern": 0, "binary": 0, "too_large": 0,
               "lockfile": 0, "minified": 0}
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        # Always use "/" separators so ignore patterns and test detection
        # behave the same on Windows.
        rel_dir = "" if rel_dir == "." else rel_dir.replace(os.sep, "/")
        keep = []
        for d in dirnames:
            rel = rel_dir + "/" + d if rel_dir else d
            if d in IGNORED_DIRS or (d.startswith(".") and d not in {".github", ".claude"}):
                skipped["ignored_dir"] += 1
            elif _ignored(rel, True, patterns):
                skipped["ignored_pattern"] += 1
            else:
                keep.append(d)
        dirnames[:] = sorted(keep)
        for fname in sorted(filenames):
            rel = rel_dir + "/" + fname if rel_dir else fname
            full = os.path.join(dirpath, fname)
            ext = os.path.splitext(fname)[1].lower()
            if fname in IGNORED_FILES:
                skipped["lockfile"] += 1
                continue
            if ext in BINARY_EXT:
                skipped["binary"] += 1
                continue
            if _ignored(rel, False, patterns):
                skipped["ignored_pattern"] += 1
                continue
            try:
                size = os.path.getsize(full)
            except OSError:
                continue
            if size > MAX_FILE_BYTES:
                skipped["too_large"] += 1
                continue
            if not _is_probably_text(full):
                skipped["binary"] += 1
                continue
            with open(full, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            lines = text.splitlines() or [""]
            if fname.endswith((".min.js", ".min.css")) or (len(text) > 2000 and len(text) / len(lines) > 400):
                skipped["minified"] += 1
                continue
            is_test = bool(re.search(r"(^|/)(tests?|__tests__|spec)(/|$)|(_test|\.test|\.spec|_spec)\.\w+$|(^|/)test_\w+\.\w+$", rel))
            files.append({"path": rel, "ext": ext, "text": text,
                          "is_test": is_test, "bytes": size})
    return files, skipped


def _resolve_import(spec: str, from_path: str, paths: Dict[str, Dict]) -> Optional[str]:
    candidates = []
    base_dir = os.path.dirname(from_path)
    if spec.startswith("."):
        if "/" in spec:   # JS-style relative import
            rel = os.path.normpath(os.path.join(base_dir, spec)).replace(os.sep, "/")
            rel = "" if rel == "." else rel
        else:             # Python relative import: .module / ..pkg.module
            dots = len(spec) - len(spec.lstrip("."))
            up = base_dir
            for _ in range(dots - 1):
                up = os.path.dirname(up)
            rel = os.path.join(up, spec.lstrip(".").replace(".", "/")).replace(os.sep, "/").strip("/")
        candidates.append(rel)
    else:
        candidates.append(spec.replace(".", "/"))
        candidates.append(spec)
    for c in candidates:
        for suffix in ("", ".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", "/__init__.py", "/index.ts",
                       "/index.js", ".go", ".rs", ".h"):
            key = (c + suffix).lstrip("./")
            if key in paths:
                return key
    # Fall back to matching by trailing path segment (e.g. "app.auth" -> "src/app/auth.py")
    tail = candidates[-1].split("/")[-1]
    for p in paths:
        if os.path.splitext(os.path.basename(p))[0] == tail:
            return p
    return None


def build_plan(root: str, task: str, budget: int = 20000, include_tests: bool = False,
               max_mention: int = 15, min_relative_score: float = 0.2) -> Dict:
    files, skipped = _scan(root, include_tests)
    terms = task_terms(task)
    explicit = {m.lower() for m in re.findall(r"[\w\-./]+\.\w{1,5}", task)}
    wants_tests = bool(re.search(r"\btests?|spec|pytest|jest|coverage\b", task, re.I))
    paths = {f["path"]: f for f in files}

    for f in files:
        path_l = f["path"].lower()
        path_parts = {stem(p) for p in split_identifier(f["path"])}
        f["outline"] = outline(f["text"], f["ext"])
        f["tokens"] = est_tokens(f["text"])
        f["outline_tokens"] = est_tokens(f["outline"])
        symbols = {stem(p) for p in split_identifier(" ".join(re.findall(r"\w+", f["outline"])))}
        body = f["text"].lower()
        score, reasons = 0.0, []
        if any(path_l.endswith(e) or os.path.basename(path_l) == os.path.basename(e) for e in explicit):
            score += 50
            reasons.append("named in task")
        for t in terms:
            if t in path_parts:
                score += 8
                reasons.append("path~" + t)
            if t in symbols:
                score += 4
                reasons.append("defines~" + t)
            hits = body.count(t)
            if hits:
                score += min(4.0, math.log2(1 + hits))
        if f["is_test"] and not wants_tests and not include_tests:
            score *= 0.5
        f["score"], f["reasons"] = score, reasons

    ranked = sorted(files, key=lambda x: (-x["score"], x["tokens"]))
    top = [f for f in ranked[:5] if f["score"] > 0]
    for f in top:
        specs = set()
        for rx in _IMPORT_RES:
            specs.update(rx.findall(f["text"]))
        for spec in specs:
            target = _resolve_import(spec, f["path"], paths)
            if target and target != f["path"]:
                dep = paths[target]
                boost = max(3.0, f["score"] * 0.3)
                dep["score"] += boost
                dep["reasons"].append("imported by " + f["path"])
    ranked = sorted(files, key=lambda x: (-x["score"], x["tokens"]))

    plan = {"full": [], "outline": [], "mention": []}
    remaining = budget
    top_score = ranked[0]["score"] if ranked else 0
    floor = top_score * min_relative_score
    for f in ranked:
        if f["score"] <= 0:
            break
        if f["score"] < floor:
            if len(plan["mention"]) < max_mention:
                plan["mention"].append({"path": f["path"], "score": round(f["score"], 1),
                                        "tokens": f["tokens"], "outline_tokens": f["outline_tokens"],
                                        "reasons": ["weak match"]})
            continue
        entry = {"path": f["path"], "score": round(f["score"], 1), "tokens": f["tokens"],
                 "outline_tokens": f["outline_tokens"], "reasons": sorted(set(f["reasons"]))[:6]}
        # Large files go in as outlines unless they are the best match or named.
        is_best = f is ranked[0]
        big = f["tokens"] > budget * 0.4 and not is_best and "named in task" not in f["reasons"]
        if f["tokens"] <= remaining and not big:
            plan["full"].append(entry)
            remaining -= f["tokens"]
        elif f["outline_tokens"] <= remaining and f["outline_tokens"] < f["tokens"]:
            plan["outline"].append(entry)
            remaining -= f["outline_tokens"]
        elif len(plan["mention"]) < max_mention:
            plan["mention"].append(entry)

    whole = sum(f["tokens"] for f in files)
    used = budget - remaining
    return {
        "root": os.path.abspath(root),
        "task": task,
        "terms": terms,
        "budget": budget,
        "plan": plan,
        "est_tokens_plan": used,
        "est_tokens_whole_repo": whole,
        "est_saved_vs_whole_repo": max(0, whole - used),
        "files_scanned": len(files),
        "skipped": skipped,
        "_files": {f["path"]: f for f in files},
    }


def format_plan(result: Dict) -> str:
    p = result["plan"]
    out = ["\U0001FA99 TokenGoblin · Treasure Map",
           "Task: {}".format(result["task"]),
           "Keywords: {}".format(", ".join(result["terms"]) or "(none: add specific names to the task)"),
           "Scanned {} files. Plan uses ~{:,} of {:,} budget tokens; whole repo would be ~{:,} "
           "(estimate).".format(result["files_scanned"], result["est_tokens_plan"], result["budget"],
                                result["est_tokens_whole_repo"])]
    for key, title, tok in (("full", "Include in FULL", "tokens"),
                            ("outline", "Include as OUTLINE (signatures only)", "outline_tokens"),
                            ("mention", "MENTION by path (ask before loading)", "tokens")):
        out.append("\n## {}".format(title))
        if not p[key]:
            out.append("- (none)")
        for e in p[key]:
            out.append("- {}  ~{:,} tok  [{}]".format(e["path"], e[tok], "; ".join(e["reasons"]) or "content match"))
    sk = {k: v for k, v in result["skipped"].items() if v}
    if sk:
        out.append("\nSkipped automatically: " + ", ".join("{} {}".format(v, k.replace("_", " ")) for k, v in sk.items()))
    out.append("\nThis ranking is keyword-based. Check that nothing essential is missing before sending.")
    return "\n".join(out)


def emit_bundle(result: Dict) -> str:
    files = result["_files"]
    out = ["# Context for: {}".format(result["task"]),
           "<!-- Built by TokenGoblin Treasure Map. ~{:,} tokens (estimate). -->".format(result["est_tokens_plan"])]
    for e in result["plan"]["full"]:
        f = files[e["path"]]
        out.append("\n## {}\n```{}\n{}\n```".format(e["path"], f["ext"].lstrip("."), f["text"].rstrip()))
    for e in result["plan"]["outline"]:
        f = files[e["path"]]
        out.append("\n## {} (outline only)\n```{}\n{}\n```".format(e["path"], f["ext"].lstrip("."), f["outline"]))
    if result["plan"]["mention"]:
        out.append("\n## Other possibly relevant files (not included; ask if needed)")
        out.extend("- {}".format(e["path"]) for e in result["plan"]["mention"])
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="goblin codemap", description="Choose the minimal code context for a task.")
    p.add_argument("root", nargs="?", default=".")
    p.add_argument("--task", required=True, help="what you want Claude to do")
    p.add_argument("--budget", type=int, default=20000, help="token budget for code context (default 20000)")
    p.add_argument("--include-tests", action="store_true", help="do not down-rank test files")
    p.add_argument("--emit", action="store_true", help="print a paste-ready context bundle")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    if not os.path.isdir(args.root):
        print("Not a directory: {}".format(args.root), file=sys.stderr)
        return 2
    result = build_plan(args.root, args.task, args.budget, args.include_tests)
    if args.emit:
        sys.stdout.write(emit_bundle(result))
    elif args.json:
        clean = {k: v for k, v in result.items() if k != "_files"}
        emit_json(clean)
    else:
        print(format_plan(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
