# Research Notes: Existing Token-Optimization Tools

Survey done in December 2026 before implementation, using GitHub search
(queries such as "claude skill token", "token optimization claude", "prompt
compression skill", "claude code token saving", "context optimizer claude",
"token-goblin") and reading the READMEs of the most relevant results. The
goal was to avoid duplicating existing work and to find an unserved gap.

## What exists

1. **Claude Code setup auditors.** Skills that audit CLAUDE.md size, MCP
   server and tool-definition overhead, skill bloat, cache health and session
   age, then recommend fixes. Valuable, but scoped to the Claude Code
   environment rather than the text a user sends.
2. **Instruction-only compression skills.** A SKILL.md with a waste checklist
   and compression patterns that Claude applies to a prompt. Useful guidance,
   but the result is not independently verified.
3. **Benchmark libraries and CLIs.** Tools that compare shorter outputs or
   smaller contexts by calling model APIs and scoring answer quality. Accurate
   measurement, but they require paid API access.
4. **Spend observability services.** Services that track and govern token
   spend across agents. Operational tooling after the fact.
5. **Context-file generators** that scan a codebase and produce a compact
   CLAUDE.md or rules file.

## Gap TokenGoblin targets

- **Verification of optimizations.** No surveyed skill checked that a
  shortened prompt kept its constraints, exact values and negations.
- **Conflict detection.** Repetition finders existed in spirit; flagging
  near-duplicates that *disagree* (different numbers or polarity) did not.
- **Summary safety.** A deterministic must-keep ledger plus a check of the
  summary against it.
- **Offline, honest numbers.** Estimates with explicit ranges and labels;
  measured counts only when the user opts in.
- **Task-scoped code context with a budget**, tiered into full files,
  outlines and mentions.

## Naming

Two unrelated GitHub projects already use the name "token-goblin" (a Python
benchmarking library/terminal app and a Go spend-governance service). This
project is distinct: a Claude Agent Skill. The README states this to avoid
confusion. No code, text or assets were copied from any surveyed project.
