"""Synthetic tests for the offline reader. No experiment data needed."""

import unittest

from .recheck import inspect


class FormatTests(unittest.TestCase):
    def test_standard_json_and_scalar(self):
        self.assertEqual(inspect(' \t{"data":[1,true,null]}\r\n').stage, "raw")
        self.assertEqual(inspect('"literal"').value, "literal")

    def test_single_fence_preserves_the_payload(self):
        result = inspect('`' * 3 + 'json\n{"a":"\\u0062", "n":1.00}\n' + '`' * 3)
        self.assertEqual(result.stage, "fence")
        self.assertIn('"n":1.00', result.payload)
        self.assertEqual(result.value["a"], "b")

    def test_extra_prose_is_not_single_fence(self):
        self.assertEqual(inspect('intro\n~~~json\n{"a":1}\n~~~\nend').stage, "extract_fenced")
        self.assertEqual(inspect('intro\n{"a":1}\nend').stage, "extract_unfenced")
        self.assertEqual(inspect('{"a":1}\n{"a":2}').stage, "multiple_documents")

    def test_duplicate_key_separate_from_syntax(self):
        result = inspect('{"outer":{"key":1,"key":2}}')
        self.assertEqual((result.stage, result.duplicates), ("raw", 1))

    def test_broken_values_remain_unparsed(self):
        for bad in ('{"x":4,}', '{"x":NaN}', r'{"x":"\z"}', '{"x":[1,2}', '{"x":1 "y":2}'):
            with self.subTest(bad=bad):
                result = inspect(bad)
                self.assertEqual(result.stage, "syntax_error")
                self.assertIsNone(result.payload)

    def test_interrupt_has_evidence_and_is_not_repaired(self):
        self.assertEqual(inspect('~~~json\n{"a":', interrupted=True).stage, "interrupted_fragment")
        self.assertEqual(inspect(None, interrupted=True).stage, "missing")


if __name__ == "__main__":
    unittest.main()
