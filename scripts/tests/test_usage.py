"""What a model call used, priced: the record every model call in the pipeline reports."""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "pipeline"))
import usage  # noqa: E402


class PriceTests(unittest.TestCase):
    def test_the_agent_s_real_session_is_priced_to_the_cent_claude_code_reported(self):
        """2026-12-03, Sonnet 5.5: Claude Code reported $0.0382701; its cache writes were 1-hour writes."""
        tokens = {"input_tokens": 6, "cache_read_tokens": 17581, "cache_write_tokens": 7650, "output_tokens": 590}
        self.assertEqual(usage.api_cost("claude-sonnet-5-5", tokens, long_writes=7650), 0.03827)
        self.assertAlmostEqual(usage.uncached_usd("claude-sonnet-5-5", tokens), 0.056374)

    def test_five_minute_writes_cost_less_than_one_hour_writes(self):
        tokens = {"cache_write_tokens": 1_000_000}
        self.assertEqual(usage.api_cost("claude-sonnet-5-5", tokens), 2.5)
        self.assertEqual(usage.api_cost("claude-sonnet-5-5", tokens, long_writes=1_000_000), 4.0)

    def test_a_dated_model_id_has_its_model_s_price(self):
        self.assertEqual(usage.price("claude-haiku-4-5-20251001"), usage.PRICES["claude-haiku-4-5"])
        self.assertIsNone(usage.price("claude-haiku-4-5-2025"))

    def test_a_model_without_a_price_saves_an_unknown_amount_not_zero(self):
        self.assertIsNone(usage.saved("claude-unknown", {"cache_read_tokens": 5}, 0.0))
        self.assertEqual(usage.api_cost("claude-unknown", {"input_tokens": 5}), 0.0)


class RecordTests(unittest.TestCase):
    def test_an_api_response_s_usage(self):
        raw = SimpleNamespace(input_tokens=900, output_tokens=300, cache_read_input_tokens=None,
                              cache_creation_input_tokens=None, cache_creation=None)
        record = usage.from_api("claude-haiku-5-5", raw, 1234)
        self.assertEqual(record, {"model": "claude-haiku-5-5", "input_tokens": 900, "cache_read_tokens": 0, "cache_write_tokens": 0,
                                  "output_tokens": 300, "api_ms": 1234, "cost_usd": 0.00024, "saved_usd": 0.0})

    def test_a_claude_code_session_adds_up_every_model_it_used(self):
        raw = {"total_cost_usd": 0.0502, "duration_api_ms": 9000, "modelUsage": {
            "claude-sonnet-5-5": {"inputTokens": 6, "outputTokens": 590, "cacheReadInputTokens": 17581,
                                  "cacheCreationInputTokens": 7650, "costUSD": 0.0382701},
            "claude-haiku-5-5": {"inputTokens": 100000, "outputTokens": 1000, "costUSD": 0.0105}}}
        record = usage.from_cli(raw, "claude-sonnet-5-5")
        self.assertEqual((record["input_tokens"], record["output_tokens"], record["api_ms"], record["cost_usd"]),
                         (100006, 1590, 9000, 0.0502))
        self.assertAlmostEqual(record["saved_usd"], 0.018104, places=6)

    def test_an_older_claude_code_without_per_model_figures(self):
        raw = {"total_cost_usd": 0.0382701, "usage": {"input_tokens": 6, "cache_read_input_tokens": 17581,
                                                      "cache_creation_input_tokens": 7650, "output_tokens": 590}}
        self.assertAlmostEqual(usage.from_cli(raw, "claude-sonnet-5-5")["saved_usd"], 0.018104, places=6)

    def test_only_a_result_with_usage_counts_as_reported(self):
        self.assertFalse(usage.reported({}))
        self.assertFalse(usage.reported({"subtype": "timeout", "modelUsage": {}}))
        self.assertTrue(usage.reported({"modelUsage": {"claude-sonnet-5-5": {}}}))
        self.assertTrue(usage.reported({"usage": {"input_tokens": 1}}))

    def test_an_infinite_number_is_not_a_crash(self):
        self.assertEqual(usage.count(float("inf")), 0)
        self.assertEqual(usage.money(float("inf")), 0.0)
        self.assertEqual(usage.from_cli({"modelUsage": {"claude-sonnet-5-5": {"inputTokens": float("inf")}}}, "m")["input_tokens"], 0)

    def test_a_session_that_never_ran_reports_zeros_and_no_saving(self):
        self.assertEqual(usage.from_cli({}, "m"), {"model": "m", "input_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0,
                                                   "output_tokens": 0, "api_ms": 0, "cost_usd": 0.0, "saved_usd": None})


class HandOverTests(unittest.TestCase):
    def test_compact_and_parse_round_trip(self):
        record = {"model": "m", "input_tokens": 6, "cache_read_tokens": 17581, "cache_write_tokens": 7650, "output_tokens": 590,
                  "api_ms": 7677, "cost_usd": 0.03827, "saved_usd": -0.002}
        text = usage.compact(record)
        self.assertNotIn("\n", text)
        self.assertNotIn('"m"', text)
        self.assertEqual(usage.parse(text), {key: value for key, value in record.items() if key != "model"})

    def test_parse_keeps_numbers_only(self):
        self.assertEqual(usage.parse(json.dumps({"input_tokens": "9", "saved_usd": True, "cost_usd": "x"})),
                         {"input_tokens": 9, "cache_read_tokens": 0, "cache_write_tokens": 0, "output_tokens": 0, "api_ms": 0,
                          "cost_usd": 0.0, "saved_usd": None})
        for nothing in ("", "nope", "[1]", "{}", "null", '{"input_tokens": 0, "cost_usd": 0}'):
            self.assertIsNone(usage.parse(nothing), nothing)

    def test_the_log_line_survives_a_partial_record(self):
        self.assertEqual(usage.line({"input_tokens": 5}), "tokens: 5 in, 0 cache read, 0 cache write, 0 out; model time 0.0 s")
        self.assertTrue(usage.line({"saved_usd": -0.5}).endswith("caching saved -$0.5000"))
        self.assertIn("0 in", usage.line(None))


if __name__ == "__main__":
    unittest.main()
