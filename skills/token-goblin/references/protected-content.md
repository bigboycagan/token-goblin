# Protected Content: What the Goblin Never Steals

Saving tokens is worthless if the optimized prompt behaves differently. This
file lists content that must survive every optimization, summary or cleanup,
and how the Hoard Guard checks it.

## Protected categories

| Category | Examples | Why |
|---|---|---|
| Hard constraints | must, never, only, at most, exactly, no more than | They define correct behavior. |
| Negations and exceptions | don't, never, except, unless, without | Dropping one inverts meaning. |
| Security and privacy | secrets, API keys, credentials, PII, auth, encryption, "do not log" | Mistakes are costly and often irreversible. |
| Destructive-action rules | production, delete, drop table, force-push, migrations, backups | Same reason. |
| Exact values | numbers and units, versions, dates, money, percentages | Approximations change results. |
| Exact identifiers | file paths, URLs, function/class names, env vars, CLI flags | A near-miss name is a wrong name. |
| Output contracts | JSON keys, column names, quoted strings, templates, required sections | Downstream code may parse them. |
| User's explicit instructions | anything the user stated directly | The user is the authority. |
| Legal / compliance text | license terms, disclaimers, regulated wording | Wording may be mandated. |
| Format-defining examples | the one example that shows the expected output | Rules alone may not convey it. |

## What may be removed

- Filler and politeness (see the playbook).
- Exact repetition (keep one copy).
- Decorative emphasis ("very", "really", "it is extremely important that").
- Duplicate examples showing the same thing.
- Noise: ANSI codes, repeated log lines, encoded blobs, trailing whitespace.

## How the Hoard Guard checks

`python3 scripts/goblin.py guard original optimized` runs three checks:

1. **Atoms**: every number, version, path, URL, identifier, flag, env var,
   quoted string and inline code span from the original must appear in the
   optimized text. Single-digit numbers are only required inside rule
   sentences ("max 3 attempts"), to avoid noise from list numbering.
2. **Constraints**: for every constraint or security sentence, the guard
   measures how many of its key words survive, both in the closest sentence
   and across the whole text. Low coverage means the rule may be lost.
3. **Negation flips**: if a negated rule ("never X") now matches a sentence
   without any negation ("X"), the guard reports a critical flip.

Verdicts: **PASS** (nothing detected as lost), **REVIEW** (possible
weakening; check), **FAIL** (restore before use).

## Limits of the guard (be honest about these)

- It is lexical, not semantic. It cannot prove meaning is preserved, and it
  can miss a rule rewritten with entirely new words.
- It can raise false alarms when a rule is legitimately rephrased with
  synonyms. In that case explain why the rewrite is equivalent, or use
  `--allow` after the user agrees.
- It does not judge tone, persona or style changes.

The guard is a seatbelt, not an autopilot: always re-read the result.
