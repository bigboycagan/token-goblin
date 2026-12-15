import unittest

from helpers import example, fixture, read  # noqa: F401
import tg_clean as C
import tg_dupes as D
import tg_guard as G


DUP_TEXT = """You are a helpful assistant for the Acme support team.
Always answer in English. Keep answers under 200 words.
Never share internal ticket IDs with customers.

## Rules
- Always answer in English.
- Keep answers under 300 words.
- Never share internal ticket IDs with customers.
- Always use JSON output for the summary field.
- Never use JSON output for the summary field.
"""


class DupesTests(unittest.TestCase):
    def setUp(self):
        self.result = D.find_duplicates(DUP_TEXT)
        self.by_type = {}
        for f in self.result["findings"]:
            self.by_type.setdefault(f["type"], []).append(f)

    def test_exact_duplicates_found(self):
        texts = {f["text"] for f in self.by_type.get("exact_duplicate", [])}
        self.assertTrue(any("ticket IDs" in t for t in texts))
        self.assertTrue(any("English" in t for t in texts))

    def test_exact_duplicate_with_constraint_needs_review(self):
        for f in self.by_type["exact_duplicate"]:
            self.assertEqual(f["risk"], "review")

    def test_number_conflict_detected(self):
        reasons = [f["reason"] for f in self.by_type.get("conflict", [])]
        self.assertTrue(any("200" in r and "300" in r for r in reasons), reasons)

    def test_negation_conflict_detected(self):
        conflicts = self.by_type.get("conflict", [])
        self.assertTrue(any("JSON" in f["text"] for f in conflicts))
        self.assertEqual(self.result["conflicts"], 2)

    def test_conflicts_never_count_as_savings(self):
        for f in self.by_type.get("conflict", []):
            self.assertEqual(f["est_tokens_wasted"], 0)

    def test_code_fences_ignored(self):
        text = "```\nprint('same line here ok')\nprint('same line here ok')\n```\n"
        self.assertEqual(D.find_duplicates(text)["findings"], [])

    def test_clean_text_has_no_findings(self):
        self.assertEqual(D.find_duplicates("Summarize the report in three bullets for executives.")["findings"], [])


class CleanTests(unittest.TestCase):
    def setUp(self):
        self.original = read(example("03-noisy-bug-report", "original.md"))

    def test_scan_finds_filler_and_log_spam(self):
        result = C.scan(self.original)
        types = {f["type"] for f in result["findings"]}
        self.assertIn("filler", types)
        self.assertIn("log_spam", types)
        self.assertGreater(result["est_recoverable_safe"], 0)

    def test_apply_keeps_rules_and_passes_guard(self):
        cleaned = C.apply_safe(self.original)
        self.assertIn("must not re-run the job against the production database", cleaned)
        self.assertIn("do not change the threshold of 10 skipped rows", cleaned)
        self.assertIn("omitted by TokenGoblin", cleaned)
        self.assertNotIn("Thank you so much", cleaned)
        self.assertEqual(G.verify(self.original, cleaned)["verdict"], "PASS")
        self.assertLess(len(cleaned), len(self.original))

    def test_apply_keeps_first_and_last_log_lines_and_errors(self):
        cleaned = C.apply_safe(self.original)
        self.assertIn("row 1001 skipped", cleaned)
        self.assertIn("row 1012 skipped", cleaned)
        self.assertIn("exceed threshold (10)", cleaned)
        self.assertIn("exit code 3", cleaned)

    def test_filler_inside_quotes_or_code_is_untouched(self):
        text = 'Print the string "in order to" exactly. Run `echo please note that`.'
        self.assertIn('"in order to"', C.apply_safe(text))
        self.assertIn("`echo please note that`", C.apply_safe(text))

    def test_ansi_and_blank_lines_removed(self):
        text = "\x1b[31mERROR\x1b[0m: boom\n\n\n\n\nnext line   \n"
        cleaned = C.apply_safe(text)
        self.assertNotIn("\x1b", cleaned)
        self.assertNotIn("\n\n\n", cleaned)
        self.assertEqual(cleaned, "ERROR: boom\n\nnext line\n")

    def test_blob_detected(self):
        result = C.scan("payload=" + "QUJD" * 60)
        self.assertIn("blob", {f["type"] for f in result["findings"]})

    def test_duplicate_constraint_paragraph_not_auto_removed(self):
        para = "Never log customer passwords or tokens."
        cleaned = C.apply_safe(para + "\n\n" + para + "\n")
        self.assertEqual(cleaned.count(para), 2)

    def test_duplicate_plain_paragraph_removed(self):
        para = "The quarterly report covers revenue and churn for the EMEA region."
        cleaned = C.apply_safe(para + "\n\n" + para + "\n")
        self.assertEqual(cleaned.count(para), 1)


if __name__ == "__main__":
    unittest.main()
