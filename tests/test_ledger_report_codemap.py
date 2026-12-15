import unittest

from helpers import fixture, read
import tg_codemap as M
import tg_ledger as L
import tg_report as R


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.source = read(fixture("conversation.md"))
        self.ledger = L.build_ledger(self.source)

    def test_constraints_captured(self):
        texts = " ".join(i["text"] for i in self.ledger["constraints"])
        self.assertIn("must not retry POST /v1/charges", texts)
        self.assertIn("never log the full card number", texts)

    def test_decision_captured(self):
        texts = " ".join(i["text"] for i in self.ledger["decisions"])
        self.assertIn("max_connections=100", texts)

    def test_open_items_captured(self):
        texts = " ".join(i["text"] for i in self.ledger["open_items"])
        self.assertIn("10s or 15s", texts)
        self.assertIn("TODO", texts)

    def test_atoms_captured(self):
        values = {a["value"] for a in self.ledger["atoms"]}
        for v in ("3.11", "0.110", "4.2s", "docs/runbooks/payments.md", "services/checkout/payments_client.py"):
            self.assertIn(v, values)

    def test_good_summary_passes(self):
        self.assertEqual(L.check_summary(self.source, read(fixture("summary_good.md")))["verdict"], "PASS")

    def test_lossy_summary_fails(self):
        result = L.check_summary(self.source, read(fixture("summary_bad.md")))
        self.assertEqual(result["verdict"], "FAIL")


class ReportTests(unittest.TestCase):
    def test_report_fields_and_labels(self):
        r = R.build_report(read(fixture("conversation.md")), read(fixture("summary_good.md")), calls=10)
        self.assertEqual(r["kind"], "estimate")
        self.assertIn("ESTIMATE", r["label"])
        self.assertGreater(r["saved_tokens"], 0)
        self.assertEqual(r["projected_saved_tokens"], r["saved_tokens"] * 10)
        self.assertLessEqual(r["saved_range"][0], r["saved_range"][1])
        self.assertEqual(r["guard"]["verdict"], "PASS")
        self.assertNotIn("projected_saved_money", r)  # never invent a price

    def test_money_only_with_user_price(self):
        r = R.build_report("a b c d e f g h", "a b c", calls=1_000_000, price_per_mtok=2.0)
        self.assertAlmostEqual(r["projected_saved_money"], r["projected_saved_tokens"] / 1e6 * 2.0, places=3)

    def test_receipt_shows_estimate_label(self):
        r = R.build_report("Please summarize this text for me.", "Summarize this text.")
        self.assertIn("ESTIMATE", R.format_receipt(r))


class CodemapTests(unittest.TestCase):
    def setUp(self):
        self.result = M.build_plan(fixture("sample_repo"),
                                   "Fix the login rate limiter: users are locked out too early",
                                   budget=1500)
        self.full = [e["path"] for e in self.result["plan"]["full"]]
        self.all_listed = self.full + [e["path"] for k in ("outline", "mention")
                                       for e in self.result["plan"][k]]

    def test_most_relevant_file_first_in_full(self):
        self.assertEqual(self.full[0], "src/app/auth/rate_limiter.py")

    def test_dependency_of_top_file_included(self):
        self.assertIn("src/app/auth/config.py", self.full)

    def test_budget_respected(self):
        self.assertLessEqual(self.result["est_tokens_plan"], 1500)

    def test_big_unrelated_file_not_in_full(self):
        self.assertNotIn("src/app/billing/invoices.py", self.full)

    def test_ignored_and_binary_files_never_listed(self):
        for path in self.all_listed:
            self.assertFalse(path.startswith("node_modules"))
            self.assertNotIn("secret.env", path)
            self.assertFalse(path.endswith((".png", ".log")))

    def test_saves_versus_whole_repo(self):
        self.assertLess(self.result["est_tokens_plan"], self.result["est_tokens_whole_repo"])

    def test_named_file_wins(self):
        r = M.build_plan(fixture("sample_repo"), "Explain passwords.py", budget=1500)
        self.assertEqual(r["plan"]["full"][0]["path"], "src/app/auth/passwords.py")

    def test_outline_is_shorter_than_file(self):
        text = read(fixture("sample_repo", "src", "app", "billing", "invoices.py"))
        outline = M.outline(text, ".py")
        self.assertIn("def invoice_line_0", outline)
        self.assertLess(len(outline), len(text))

    def test_emit_bundle_contains_code(self):
        bundle = M.emit_bundle(self.result)
        self.assertIn("class LoginRateLimiter", bundle)
        self.assertIn("```py", bundle)


if __name__ == "__main__":
    unittest.main()
