import unittest

from helpers import example, fixture, read  # noqa: F401
import tg_guard as G
import tg_protect as P


class ProtectTests(unittest.TestCase):
    def test_extracts_core_atoms(self):
        text = ('Use Python 3.11 and run `pytest -q` on tests/test_api.py with --maxfail.\n'
                'Read OPENAI_KEY from env. Docs: https://example.com/docs. Output "DONE".\n'
                'Call getUserName and user_id. Budget is $1,200 and 15% margin.')
        values = {a["value"] for a in P.extract_atoms(text)}
        for expected in ("3.11", "pytest -q", "tests/test_api.py", "--maxfail", "OPENAI_KEY",
                         "https://example.com/docs", "DONE", "getUserName", "user_id", "$1,200", "15%"):
            self.assertIn(expected, values)

    def test_list_markers_are_not_atoms(self):
        values = {a["value"] for a in P.extract_atoms("1. First step\n2. Second step")}
        self.assertEqual(values, set())

    def test_single_digit_protected_inside_rules(self):
        values = {a["value"] for a in P.extract_atoms("Retry at most 3 times.")}
        self.assertIn("3", values)

    def test_timestamps_are_not_versions(self):
        kinds = {(a["kind"], a["value"]) for a in P.extract_atoms("10:00:01.123 started")}
        self.assertNotIn(("version", "01.123"), kinds)

    def test_constraint_classification(self):
        self.assertIn("constraint", P.classify_sentence("Never share ticket IDs."))
        self.assertIn("security", P.classify_sentence("Do not log the password."))
        self.assertIn("constraint", P.classify_sentence("Keep it under 200 words."))
        self.assertEqual(P.classify_sentence("Nevertheless, the weather was nice."), [])

    def test_descriptive_dont_is_not_a_rule(self):
        self.assertNotIn("constraint", P.classify_sentence("Customers don't like long answers."))
        self.assertIn("constraint", P.classify_sentence("Please don't use emojis."))


class GuardTests(unittest.TestCase):
    def test_identical_text_passes(self):
        text = read(example("01-system-prompt", "original.md"))
        self.assertEqual(G.verify(text, text)["verdict"], "PASS")

    def test_good_rewrite_passes(self):
        r = G.verify(read(example("05-caught-by-the-guard", "original.md")),
                     read(example("05-caught-by-the-guard", "good-rewrite.md")))
        self.assertEqual(r["verdict"], "PASS", r["findings"])

    def test_bad_rewrite_fails_with_negation_flip(self):
        r = G.verify(read(example("05-caught-by-the-guard", "original.md")),
                     read(example("05-caught-by-the-guard", "bad-rewrite.md")))
        self.assertEqual(r["verdict"], "FAIL")
        types = {f["type"] for f in r["findings"]}
        self.assertIn("negation_flip", types)
        self.assertIn("missing_atom", types)
        missing = {f.get("value") for f in r["findings"] if f["type"] == "missing_atom"}
        self.assertTrue({"3.11", "50", "85", "pytest -q"} <= missing, missing)

    def test_dropped_number_fails(self):
        r = G.verify("Keep answers under 120 words.", "Keep answers short.")
        self.assertEqual(r["verdict"], "FAIL")

    def test_changed_number_fails(self):
        r = G.verify("Retry at most 3 times.", "Retry at most 5 times.")
        self.assertEqual(r["verdict"], "FAIL")

    def test_dropped_negation_fails(self):
        r = G.verify("Never delete rows from the production database.",
                     "Delete rows from the production database.")
        self.assertEqual(r["verdict"], "FAIL")
        self.assertIn("negation_flip", {f["type"] for f in r["findings"]})

    def test_negation_moved_to_heading_passes(self):
        original = "Never use eval. Never use pickle on untrusted input."
        optimized = "Never:\n- use eval\n- use pickle on untrusted input"
        self.assertNotEqual(G.verify(original, optimized)["verdict"], "FAIL")

    def test_dropped_security_rule_fails(self):
        r = G.verify("Summarize the file. Do not include API keys in the output.",
                     "Summarize the file.")
        self.assertEqual(r["verdict"], "FAIL")

    def test_filler_removal_passes(self):
        r = G.verify("I would like you to please summarize this article in 3 bullet points. Thank you so much!",
                     "Summarize this article in 3 bullet points.")
        self.assertEqual(r["verdict"], "PASS", r["findings"])

    def test_emphasis_only_sentence_is_info(self):
        r = G.verify("It is very important that you are careful. Answer in English.",
                     "Answer in English.")
        self.assertEqual(r["verdict"], "PASS", r["findings"])

    def test_allow_accepts_user_approved_removal(self):
        original = "Use Python 3.8 compatible syntax. Answer briefly."
        optimized = "Answer briefly."
        self.assertEqual(G.verify(original, optimized)["verdict"], "FAIL")
        self.assertEqual(G.verify(original, optimized, allow=["Python 3.8"])["verdict"], "PASS")

    def test_quoted_output_format_protected(self):
        r = G.verify('Reply with "APPROVED" or "REJECTED" only.', "Reply with approval status only.")
        self.assertEqual(r["verdict"], "FAIL")

    def test_rephrased_refund_rule_passes(self):
        original = "If a customer asks for a refund, you should not promise a refund."
        optimized = "Refunds: do not promise one."
        self.assertEqual(G.verify(original, optimized)["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
