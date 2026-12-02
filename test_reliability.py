import unittest

from benchmark import SCHEMA, ReplayProvider, benchmark
from reliability import validate_response


class ReliabilityTests(unittest.TestCase):
    def test_fenced_json_is_only_accepted_when_enabled(self):
        text = '```json\n{"count":2}\n```'
        self.assertFalse(validate_response(lambda _: text, SCHEMA).accepted)
        result = validate_response(lambda _: text, SCHEMA, repair=True)
        self.assertEqual(result.value, {"count": 2})
        self.assertTrue(result.repaired)

    def test_duplicate_and_nonfinite_fail(self):
        for text in ('{"count":0,"count":1}', '{"count":NaN}', '{"count":1e309}'):
            response = validate_response(ReplayProvider([text]), SCHEMA)
            self.assertEqual(response.failures, ["invalid_json"])

    def test_retry_is_bounded_and_handles_schema_errors(self):
        result = validate_response(
            ReplayProvider(['{"count":"1"}', '{"count":1}']), SCHEMA, max_attempts=2
        )
        self.assertEqual(result.attempts, 2)
        self.assertEqual(result.failures, ["schema_mismatch"])
        self.assertTrue(result.accepted)

    def test_external_schema_references_are_disallowed(self):
        with self.assertRaisesRegex(ValueError, "local"):
            validate_response(lambda _: "1", {"$ref": "https://example.test/schema"})

    def test_benchmark_compares_equal_seeded_cases(self):
        stats = benchmark()["strategies"]
        self.assertEqual(stats["validation_only"]["provider_calls"], 100)
        self.assertGreater(
            stats["repair_and_retry"]["acceptance_rate"],
            stats["validation_only"]["acceptance_rate"],
        )
