import unittest

from lab.compatibility import refusals

OUTPUT = """\
[load] rejected old_syntax: `copy enum` was removed (src/job.blood) at src/job.blood:3:1
 --> src/job.blood:3:1
[check] rejected dot_call: no method `.min` on `u64` (a.b) at src/order.blood:157:26 (expr 354)
[check] unsupported construct: index_nominal (a.c) at src/order.blood:17:17 (expr 27)
error: 2 definition(s) refused
"""


class CompatibilityTest(unittest.TestCase):
    def test_refusals_are_counted_by_code_and_by_file(self):
        codes, files = refusals(OUTPUT)
        self.assertEqual(codes, {"construct": 1, "dot_call": 1, "old_syntax": 1})
        self.assertEqual(files, 2)

    def test_accepted_output_has_no_refusals(self):
        self.assertEqual(refusals("ok: 12 definitions\n"), ({}, 0))


if __name__ == "__main__":
    unittest.main()
