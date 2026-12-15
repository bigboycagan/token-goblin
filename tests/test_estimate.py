import unittest

from helpers import fixture, read  # noqa: F401  (sets sys.path)
import tg_estimate as E


class EstimateTests(unittest.TestCase):
    def test_empty_text(self):
        est = E.estimate("")
        self.assertEqual(est["tokens"], 0)
        self.assertEqual(est["low"], 0)
        self.assertEqual(est["high"], 0)

    def test_simple_sentence_close_to_bpe_baseline(self):
        # "Hello, world!" is 4 pieces in common BPE tokenizers.
        self.assertEqual(E.base_count("Hello, world!"), 4)

    def test_label_is_estimate(self):
        est = E.estimate("Some text")
        self.assertEqual(est["kind"], "estimate")
        self.assertIn("ESTIMATE", est["label"])
        self.assertIn("not a tokenizer", est["label"])

    def test_range_brackets_point_estimate(self):
        text = "The quick brown fox jumps over the lazy dog. " * 20
        est = E.estimate(text)
        self.assertLessEqual(est["low"], est["tokens"])
        self.assertGreaterEqual(est["high"], est["tokens"])
        self.assertGreater(est["high"], est["low"])

    def test_monotonic_in_length(self):
        short = E.tokens("Review this function for bugs.")
        longer = E.tokens("Review this function for bugs. Then suggest tests and explain each change.")
        self.assertGreater(longer, short)

    def test_classifies_code(self):
        code = read(fixture("sample_repo", "src", "app", "auth", "rate_limiter.py"))
        self.assertEqual(E.classify(code), "code")

    def test_classifies_prose(self):
        self.assertEqual(E.classify("Please write a short poem about the ocean and the moon."), "prose")

    def test_classifies_cjk(self):
        self.assertEqual(E.classify("这是一个用于测试的中文句子，我们需要估算令牌数量。"), "cjk")

    def test_cjk_costs_more_per_char_than_english(self):
        zh = "这是一个用于测试的中文句子"
        en = "this is an english sentence"
        self.assertGreater(E.tokens(zh) / len(zh), E.tokens(en) / len(en))

    def test_prose_chars_per_token_is_plausible(self):
        # English prose for Claude-family tokenizers is roughly 3-4.5 chars/token.
        text = read(fixture("conversation.md"))
        ratio = len(text) / E.tokens(text)
        self.assertGreater(ratio, 2.5)
        self.assertLess(ratio, 5.0)

    def test_measure_without_sdk_reports_error_not_number(self):
        try:
            import anthropic  # noqa: F401
            self.skipTest("anthropic SDK installed; offline behaviour not testable here")
        except ImportError:
            pass
        value, err = E.measure("hello")
        self.assertIsNone(value)
        self.assertIn("anthropic", err)


if __name__ == "__main__":
    unittest.main()
