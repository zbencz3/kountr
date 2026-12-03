"""What one model call used: tokens, cache reads and writes, time, dollars, and what caching saved.

The same small record for every model call the pipeline makes, so the numbers add up across steps:

    {"model", "input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens",
     "api_ms", "cost_usd", "saved_usd"}

`input_tokens` is the uncached part of the prompt only, as the API reports it. `saved_usd` is what the same
tokens would have cost with no cache at all, minus what they did cost; a run that only wrote to the cache
saves a negative amount, and that is reported as it is. It is None for a model missing from PRICES.

With a Claude Code subscription token the agent's dollars are the list-price equivalent Claude Code
reports, not an invoice.
"""
from __future__ import annotations

import json
import re

# US dollars per million tokens: (input, output, cache read). Cache writes cost 1.25x input for the
# 5-minute cache and 2x for the 1-hour cache. From Anthropic's price list, 2026-11.
PRICES = {
    "claude-fable-5-2": (8.00, 40.00, 0.20),
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-sonnet-5": (2.00, 10.00, 0.20),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
    "claude-haiku-4-5": (1.00, 5.00, 0.10),
}
DATED = re.compile(r"-\d{8}$")


def price(model: str):
    """(input, output, cache read) for a model id, a dated one (claude-haiku-4-5-20251001) included."""
    return PRICES.get(model) or PRICES.get(DATED.sub("", str(model)))


TOKENS = ("input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens")
LIMIT = 10**10  # a count at or above this is not a token count


def count(value) -> int:
    """A token count or a duration: a whole number from 0 up, or 0 for anything else."""
    if isinstance(value, bool):
        return 0
    try:
        number = int(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0
    return number if 0 <= number < LIMIT else 0


def uncached_usd(model: str, tokens: dict) -> float | None:
    """What these tokens would cost if nothing were cached."""
    rates = price(model)
    if rates is None:
        return None
    prompt = sum(count(tokens.get(name)) for name in ("input_tokens", "cache_read_tokens", "cache_write_tokens"))
    return prompt * rates[0] / 1e6 + count(tokens.get("output_tokens")) * rates[1] / 1e6


def saved(model: str, tokens: dict, cost: float) -> float | None:
    full = uncached_usd(model, tokens)
    return None if full is None else round(full - cost, 6)


def from_api(model: str, raw, api_ms: int) -> dict:
    """The record for one Messages API response's `usage` object."""
    tokens = {
        "input_tokens": count(getattr(raw, "input_tokens", 0)),
        "cache_read_tokens": count(getattr(raw, "cache_read_input_tokens", 0)),
        "cache_write_tokens": count(getattr(raw, "cache_creation_input_tokens", 0)),
        "output_tokens": count(getattr(raw, "output_tokens", 0)),
    }
    split = getattr(raw, "cache_creation", None)
    long_writes = count(getattr(split, "ephemeral_1h_input_tokens", 0)) if split is not None else 0
    cost = api_cost(model, tokens, long_writes)
    return {"model": model, **tokens, "api_ms": count(api_ms), "cost_usd": cost, "saved_usd": saved(model, tokens, cost)}


def api_cost(model: str, tokens: dict, long_writes: int = 0) -> float:
    """Dollars at list price. Writes count as 5-minute writes unless `long_writes` of them were 1-hour."""
    rates = price(model)
    if rates is None:
        return 0.0
    base_in, base_out, read = rates
    writes = count(tokens.get("cache_write_tokens"))
    long_writes = min(count(long_writes), writes)
    total = (count(tokens.get("input_tokens")) * base_in + count(tokens.get("cache_read_tokens")) * read
             + (writes - long_writes) * base_in * 1.25 + long_writes * base_in * 2
             + count(tokens.get("output_tokens")) * base_out)
    return round(total / 1e6, 6)


def reported(raw: dict) -> bool:
    """Whether a Claude Code result says what the session used. A run stopped before the model was called,
    or one that timed out or printed nothing readable, says nothing, and that is not the same as zero."""
    return isinstance(raw.get("modelUsage"), dict) and bool(raw["modelUsage"]) or isinstance(raw.get("usage"), dict)


def from_cli(raw: dict, model: str) -> dict:
    """The record for a Claude Code result (`claude -p --output-format json`), summed over every model the
    session used. Dollars are the ones Claude Code reports; the saving is worked out per model."""
    per_model = raw.get("modelUsage") if isinstance(raw.get("modelUsage"), dict) else {}
    tokens = dict.fromkeys(TOKENS, 0)
    saving, known = 0.0, bool(per_model)
    for name, entry in per_model.items():
        if not isinstance(entry, dict):
            continue
        part = {"input_tokens": count(entry.get("inputTokens")), "cache_read_tokens": count(entry.get("cacheReadInputTokens")),
                "cache_write_tokens": count(entry.get("cacheCreationInputTokens")), "output_tokens": count(entry.get("outputTokens"))}
        for key in TOKENS:
            tokens[key] += part[key]
        part_saving = saved(str(name), part, money(entry.get("costUSD")))
        if part_saving is None:
            known = False
        else:
            saving += part_saving
    if not per_model and isinstance(raw.get("usage"), dict):
        # An older Claude Code without per-model figures: the session total, priced as the requested model.
        usage = raw["usage"]
        tokens = {"input_tokens": count(usage.get("input_tokens")), "cache_read_tokens": count(usage.get("cache_read_input_tokens")),
                  "cache_write_tokens": count(usage.get("cache_creation_input_tokens")), "output_tokens": count(usage.get("output_tokens"))}
    cost = money(raw.get("total_cost_usd"))
    if not per_model:
        result = saved(model, tokens, cost) if any(tokens.values()) else None
    else:
        result = round(saving, 6) if known else None
    return {"model": model, **tokens, "api_ms": count(raw.get("duration_api_ms")), "cost_usd": round(cost, 6), "saved_usd": result}


def money(value) -> float:
    try:
        amount = float(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    return amount if 0 <= amount < 1000 else 0.0


def line(record: dict) -> str:
    """One log line. Missing fields read as 0, so a partial record still prints."""
    record = record if isinstance(record, dict) else {}
    saving = record.get("saved_usd")
    return (f"tokens: {count(record.get('input_tokens'))} in, {count(record.get('cache_read_tokens'))} cache read, "
            f"{count(record.get('cache_write_tokens'))} cache write, {count(record.get('output_tokens'))} out; "
            f"model time {count(record.get('api_ms')) / 1000:.1f} s"
            + (f"; caching saved {'-' if saving < 0 else ''}${abs(saving):.4f}" if isinstance(saving, (int, float)) and not isinstance(saving, bool) else ""))


def compact(record: dict) -> str:
    """One line of JSON with numbers only, safe as a workflow output value."""
    keep = {key: record.get(key) for key in (*TOKENS, "api_ms", "cost_usd", "saved_usd")}
    return json.dumps(keep, separators=(",", ":"), sort_keys=True)


def parse(text: str) -> dict | None:
    """Read a `compact` line back, strictly: known keys, numbers only. Anything else is None, and so is a
    record of nothing at all (no tokens, no time, no cost): that step never reached the model."""
    try:
        data = json.loads(text) if text else None
    except ValueError:
        return None
    if not isinstance(data, dict) or not data:
        return None
    record = {key: count(data.get(key)) for key in (*TOKENS, "api_ms")}
    record["cost_usd"] = round(money(data.get("cost_usd")), 6)
    saving = data.get("saved_usd")
    record["saved_usd"] = round(float(saving), 6) if isinstance(saving, (int, float)) and not isinstance(saving, bool) \
        and -1000 < saving < 1000 else None
    if not any(record[key] for key in (*TOKENS, "api_ms", "cost_usd")):
        return None
    return record
