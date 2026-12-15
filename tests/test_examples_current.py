"""Fail if the outputs published in examples/ no longer match the scripts."""

import os
import sys
import unittest

from helpers import ROOT, read

sys.path.insert(0, os.path.join(ROOT, "tools"))
import render_examples  # noqa: E402


class ExamplesCurrentTests(unittest.TestCase):
    def test_outputs_are_current(self):
        for out, args in render_examples.OUTPUTS:
            stored = read(os.path.join(ROOT, "examples", out))
            self.assertEqual(stored, render_examples.render(args),
                             "examples/{} is stale; run python3 tools/render_examples.py".format(out))


if __name__ == "__main__":
    unittest.main()
