"""Compare validation alone with bounded retries on synthetic provider responses."""

import argparse
import json
import random
import time
from collections import Counter

from reliability import validate_response

SCHEMA = {
    "type": "object",
    "properties": {"count": {"type": "integer", "minimum": 0}},
    "required": ["count"],
    "additionalProperties": False,
}


class ReplayProvider:
    def __init__(self, responses):
        self.responses = iter(responses)

    def __call__(self, previous_failure):
        return next(self.responses)


def benchmark(size=100, seed=42):
    if not 1 <= size <= 10000:
        raise ValueError("size must be in 1..10000")
    rng = random.Random(seed)  # noqa: S311 - deterministic fixtures
    cases = []
    for _ in range(size):
        valid = json.dumps({"count": rng.randrange(101)})
        initial = rng.choice(
            [valid, "```json\n" + valid + "\n```", valid[:-1], '{"count":"wrong"}']
        )
        retry = valid if rng.random() < 0.8 else initial
        cases.append((initial, retry))
    reports = {}
    for name, options in [
        ("validation_only", {"max_attempts": 1}),
        ("repair_and_retry", {"max_attempts": 2, "repair": True}),
    ]:
        start = time.perf_counter()
        results = [validate_response(ReplayProvider(case), SCHEMA, **options) for case in cases]
        elapsed = time.perf_counter() - start
        reports[name] = {
            "acceptance_rate": sum(result.accepted for result in results) / len(results),
            "provider_calls": sum(result.attempts for result in results),
            "failure_counts": dict(Counter(f for result in results for f in result.failures)),
            "elapsed_ms": elapsed * 1000,
        }
    return {"source": "seeded synthetic replay", "cases": size, "seed": seed, "strategies": reports}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.size, args.seed), indent=2))
