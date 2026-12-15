# Code Context Guide

Dumping a whole repository into context is the most common way to waste
tokens in coding work. Give Claude the smallest set of code that lets it do
the task correctly.

## The Treasure Map (`goblin codemap`)

```bash
python3 scripts/goblin.py codemap ./repo --task "fix the login rate limiter" --budget 20000
```

It ranks files by:
1. Files named in the task (strongest signal).
2. Task keywords in the file path.
3. Task keywords in defined symbols (functions, classes, exports).
4. Task keywords in the file body (weak signal).
5. A boost for files imported by the top matches (dependencies you need to
   understand the code).

Test files are down-ranked unless the task mentions tests. Lockfiles,
binaries, `node_modules`, build output, minified files, files over 1 MB, and
anything in `.gitignore`, `.goblinignore` or `.claudeignore` are skipped.

Then it packs the budget: **FULL** files first, **OUTLINE** (imports and
signatures only) when a whole file does not fit, and **MENTION** for the
rest of the relevant files.

## Tactics that save the most

- **Diffs over files.** For reviews, send `git diff` (with a few lines of
  context), not whole files.
- **Failing test plus stack trace.** For bugs, the failing test, the exact
  error, and the frames in the user's code usually beat the whole module.
- **Interfaces over implementations.** Outlines of dependencies are often
  enough; load the body only if Claude needs it.
- **One representative example.** For "follow our pattern" requests, one
  good existing file beats ten similar ones.
- **Trim generated content.** Lockfiles, snapshots, migrations history,
  vendored code and fixtures rarely help.
- **Load on demand.** In tools that can read files (Claude Code), start with
  the plan's FULL files and let Claude request more, instead of reading
  directories up front.

## When to send more

Send more context when the task is cross-cutting (renames, architecture
reviews, security audits) or when Claude reports it needs a file. A cheap
prompt that produces a wrong change is the most expensive outcome.

## Limitations

The ranking is keyword-based. It can miss relevant files that share no
vocabulary with the task (for example, dependency injection wiring or
configuration loaded by name). Always look at the plan before sending.
