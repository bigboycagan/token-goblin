# Summarization Templates

Compact templates for token-efficient summaries. Fill every section that has
content and delete sections that would say "none". Before writing, run
`goblin ledger source.md`; after writing, run
`goblin ledger source.md --check summary.md`.

General rules:
- Keep constraints, exact values and identifiers verbatim.
- Keep decisions with a one-clause reason ("chose X because Y").
- Keep open questions open. Never invent an answer or upgrade a proposal to
  a decision.
- Prefer fragments and bullets over sentences.
- Attribute only when it matters ("user requires", "vendor says").

## 1. Conversation handoff (continue in a new chat)

```
## Goal
<one line: what the user is trying to achieve>

## Context
- <stack, versions, environment>
- <key facts established>

## Decisions
- <decision> (because <reason>)

## Constraints (verbatim)
- <rule>

## Current state
- Done: <...>
- In progress: <...>

## Open questions / next steps
- <question or TODO>

## Key references
- <paths, URLs, identifiers, error messages>
```

## 2. Technical document

```
## Purpose
<one line>

## Key points
- <claim + number/version where given>

## Requirements & constraints (verbatim where possible)
- <...>

## Interfaces / data formats
- <endpoints, schemas, field names exactly>

## Caveats
- <known limitations, risks>
```

## 3. Debugging session

```
## Symptom
<exact error message and where it appears>

## Environment
<versions, OS, config that matters>

## Tried
- <attempt> -> <result>

## Root cause (or best hypothesis, labelled as such)
<...>

## Fix / next step
<...>
```

## 4. Meeting or thread

```
## Decisions
- <decision> — owner: <name>

## Action items
- [ ] <task> — owner, due date if stated

## Open questions
- <...>

## Notable context
- <only what affects the above>
```

## Compression targets

Do not chase a fixed ratio. A good summary is as short as possible while the
ledger check passes. For very long sources, summarize in chunks, then
summarize the chunk summaries, checking each level against its ledger.
