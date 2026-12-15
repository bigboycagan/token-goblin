# Optimization Playbook

Techniques for rewriting prompts with fewer tokens and the same behavior.
Apply them in order; stop when the next technique would risk meaning.

## Contents
1. Delete filler
2. Collapse repetition
3. Compress phrasing
4. Restructure into bullets
5. Trim examples (carefully)
6. Things that look wasteful but are not
7. Level cheat sheet

## 1. Delete filler

Filler carries no instruction. Remove it outright.

| Before | After |
|---|---|
| I would like you to please review this code. | Review this code. |
| Please note that the API is rate limited. | The API is rate limited. |
| Thank you so much in advance! | (delete) |
| As an AI language model, you should... | (delete the clause) |
| I hope this helps. Let me know if you have any questions. | (delete) |

Politeness to Claude is fine but costs tokens on every call; for system
prompts sent thousands of times, it adds up.

## 2. Collapse repetition

Prompts that grew over time often restate rules. Keep **one** copy, in the
section where it matters most, and merge any extra detail from the other
copies into it.

Before:
```
Always answer in English. Keep answers short.
...
## Rules
- Answers must be in English.
- Be brief.
```
After:
```
## Rules
- Answer in English, briefly.
```

If the copies **disagree** (different numbers, one negated), it is a
conflict, not repetition. Ask the user which is correct.

## 3. Compress phrasing

| Wordy | Tight |
|---|---|
| in order to | to |
| due to the fact that | because |
| at this point in time | now |
| in the event that | if |
| with regard to | about |
| a large number of | many |
| is able to | can |
| make sure that you | ensure |
| It is very important that you always X | Always X |

Keep emphasis that changes priority ("This overrides all other rules").
Drop emphasis that is decoration ("very", "really", "extremely").

## 4. Restructure into bullets

Long prose paragraphs of rules become short imperative bullets. Group by
topic with short headings. Bullets save tokens and are easier for Claude to
follow.

Before (≈60 words):
> When you are writing the summary, I would like you to make sure that it is
> written in a way that a non-technical manager could understand, and it
> should not be longer than about 150 words, and you should also avoid using
> any jargon or acronyms unless you explain them.

After (≈25 words):
> Summary rules:
> - Audience: non-technical manager.
> - Max 150 words.
> - No unexplained jargon or acronyms.

## 5. Trim examples (carefully)

Examples are expensive but powerful. Keep:
- at least one example whenever the original used examples to define an
  output format or tone;
- examples that show an edge case a rule cannot express.

Remove examples that duplicate each other. Shorten long example bodies with
`...` only when the omitted part is not what the example demonstrates.

## 6. Things that look wasteful but are not

Never compress these away:
- Negations and exceptions ("never", "except when", "unless").
- Exact output formats: JSON keys, column names, quoted strings, templates.
- Numbers, limits, versions, file paths, URLs, identifiers, CLI flags.
- Security, privacy, compliance and safety instructions.
- Role or audience definitions that change behavior.
- The reason behind a rule when it helps Claude handle unseen cases
  ("No ellipses, because a TTS engine reads this aloud"). One short clause
  is enough.
- Delimiters that separate instructions from data (XML-style tags,
  fenced blocks). They prevent prompt-injection-like confusion.

## 7. Level cheat sheet

| Level | Does | Typical saving |
|---|---|---|
| nibble | Sections 1 and 2 (exact repeats only) | small |
| munch | Sections 1 to 4 | moderate |
| feast | Sections 1 to 5, aggressive restructuring | largest |

Typical savings vary widely by input; always report the measured or
estimated number from `goblin report`, never a number from this table.
