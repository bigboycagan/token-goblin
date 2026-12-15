# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-15

### Added
- `token-goblin` Agent Skill (`SKILL.md`) with the Hoard Rules and five
  workflows: optimize, clean, summarize, estimate, code context.
- `goblin.py` CLI (standard library only) with `estimate`, `clean`, `dupes`,
  `guard`, `report`, `ledger` and `codemap` commands, all with `--json`.
- Hoard Guard: missing-atom, dropped-constraint and negation-flip detection.
- Conflict detection for near-identical instructions that disagree.
- Optional measured token counts via the Anthropic `count_tokens` API.
- Reference docs: optimization playbook, protected content, summarization
  templates, code-context guide, token estimation, CLI reference.
- Claude Code plugin marketplace manifest and upload-ready `dist/token-goblin.zip`.
- Examples with stored real outputs, model-in-the-loop eval prompts, and a
  unittest suite run in CI on Python 3.8 to 3.13.
