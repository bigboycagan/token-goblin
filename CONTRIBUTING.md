# Contributing to TokenGoblin

Thanks for helping guard the hoard!

## Ground rules

1. **Safety first.** A change that saves tokens but lets the guard miss a
   dropped constraint is a regression. Add a test for every new pattern.
2. **Honest numbers.** Never present an estimate as exact. Keep the
   `ESTIMATE` / `MEASURED` labels intact.
3. **Standard library only** in `skills/token-goblin/scripts/`. Optional
   integrations must be imported lazily and fail gracefully.
4. **Python 3.8+** compatible syntax.

## Development

```bash
cd tests && python3 -m unittest discover -v   # run the suite
python3 tools/render_examples.py              # after changing script output
python3 tools/build_zip.py                    # after changing anything in skills/
```

The test suite fails if `dist/token-goblin.zip` or the stored outputs in
`examples/` are stale, so run both tools before committing.

## Good first contributions

- Filler patterns and constraint markers for other languages.
- Outline (signature) patterns and import resolution for more languages.
- Real-world before/after examples (only with permission to share; remove
  anything sensitive).
- False-positive reports for the Hoard Guard, with a minimal reproduction.

## Pull requests

- Keep `SKILL.md` under 500 lines; put detail in `references/`.
- Describe what changed and how you tested it.
- By contributing you agree your work is released under the MIT License.
