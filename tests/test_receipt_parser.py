import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import receipt_parser


class QuantityTests(unittest.TestCase):
    def test_decimal_and_hex(self):
        self.assertEqual(receipt_parser.parse_quantity('21000'), 21000)
        self.assertEqual(receipt_parser.parse_quantity('0x5208'), 21000)

    def test_blank_and_none(self):
        self.assertEqual(receipt_parser.parse_quantity(None), 0)
        self.assertEqual(receipt_parser.parse_quantity(''), 0)
        self.assertEqual(receipt_parser.parse_quantity('  '), 0)

    def test_boolean_is_integer_like(self):
        self.assertEqual(receipt_parser.parse_quantity(True), 1)

    def test_invalid_text_raises(self):
        with self.assertRaises(ValueError):
            receipt_parser.parse_quantity('not-a-number')

    def test_fractional_float_raises(self):
        with self.assertRaises(ValueError):
            receipt_parser.parse_quantity(1.5)


class StatusTests(unittest.TestCase):
    def test_numeric_statuses(self):
        self.assertTrue(receipt_parser.is_failed({'status': 0}))
        self.assertFalse(receipt_parser.is_failed({'status': 1}))

    def test_string_statuses(self):
        self.assertTrue(receipt_parser.is_failed({'status': '0x0'}))
        self.assertFalse(receipt_parser.is_failed({'status': 'success'}))

    def test_missing_status_is_not_failed(self):
        self.assertFalse(receipt_parser.is_failed({}))

    def test_unknown_status_raises(self):
        with self.assertRaises(ValueError):
            receipt_parser.is_failed({'status': 'reverted'})


class LogTests(unittest.TestCase):
    def test_missing_logs_are_zero(self):
        self.assertEqual(receipt_parser.log_count({}), 0)

    def test_logs_must_be_list(self):
        with self.assertRaises(ValueError):
            receipt_parser.log_count({'logs': 'nope'})


class PayloadTests(unittest.TestCase):
    def test_array_payload(self):
        payload = [{'transactionHash': '0x1'}, {'transactionHash': '0x2'}]
        self.assertEqual(len(receipt_parser.receipt_list(payload)), 2)

    def test_nested_payload(self):
        payload = {'result': [{'transactionHash': '0x1'}]}
        self.assertEqual(receipt_parser.receipt_list(payload)[0]['transactionHash'], '0x1')

    def test_single_object_payload(self):
        payload = {'transactionHash': '0x1'}
        self.assertEqual(len(receipt_parser.receipt_list(payload)), 1)

    def test_non_object_item_raises(self):
        with self.assertRaises(ValueError):
            receipt_parser.receipt_list([1])


class SummaryTests(unittest.TestCase):
    def test_summary_fields(self):
        receipt = {
            'transactionHash': '0xabc',
            'blockNumber': '0x10',
            'gasUsed': '0x5208',
            'logs': [{}, {}],
            'status': '0x0',
        }
        summary = receipt_parser.summarize(receipt)
        self.assertEqual(summary['gasUsed'], 21000)
        self.assertEqual(summary['logCount'], 2)
        self.assertTrue(summary['failed'])


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.path = Path(self.tempdir.name) / 'receipts.json'

    def write_payload(self, payload):
        self.path.write_text(json.dumps(payload), encoding='utf-8')

    def test_failed_only_filters_output(self):
        self.write_payload([
            {'transactionHash': '0x1', 'gasUsed': '0x1', 'logs': [], 'status': '0x1'},
            {'transactionHash': '0x2', 'gasUsed': '0x2', 'logs': [{}], 'status': '0x0'},
        ])
        out = io.StringIO()
        with redirect_stdout(out):
            code = receipt_parser.main([str(self.path), '--failed-only'])
        self.assertEqual(code, 0)
        lines = out.getvalue().strip().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn('tx=0x2', lines[0])
        self.assertIn('status=failed', lines[0])

    def test_missing_file_returns_two(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = receipt_parser.main([str(self.path)])
        self.assertEqual(code, 2)
        self.assertIn('error:', err.getvalue())


if __name__ == '__main__':
    unittest.main()
