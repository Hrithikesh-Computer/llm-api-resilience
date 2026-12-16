from __future__ import annotations

import json
import random
import statistics
import sys
from pathlib import Path
from typing import Any

from llm_resilience.fake_transport import FakeTransport
from llm_resilience.inhouse_adapter import InHouseChatAdapter
from llm_resilience.policy import CapabilityRegistry
from llm_resilience.types import CanonicalRequest


ROOT = Path(__file__).resolve().parents[1]


def run_evaluations() -> list[dict[str, Any]]:
    cases = json.loads((ROOT / "evals" / "cases.json").read_text(encoding="utf-8"))
    if not cases:
        raise ValueError("the evaluation case set must not be empty")
    registry = CapabilityRegistry(ROOT / "config" / "capabilities.json")
    results: list[dict[str, Any]] = []

    for case in cases:
        seeded_results = []
        failure_categories: set[str] = set()
        seed = case.get("seed", 0)
        random.seed(seed)
        for _ in range(case.get("runs", 1)):
            transport = FakeTransport()
            client = InHouseChatAdapter(transport, registry, case["alias"])
            response = client.generate(CanonicalRequest(**case["request"]))
            payload = transport.calls[-1]["payload"]
            failures = []
            mapping_failures = [
                f"payload field {key!r} did not match"
                for key, expected in case["expected_payload"].items()
                if payload.get(key) != expected
            ]
            if mapping_failures:
                failure_categories.add("field_mapping")
                failures.extend(mapping_failures)
            forbidden = [
                f"forbidden payload field {key!r} was present"
                for key in case["absent_payload_fields"]
                if key in payload
            ]
            if forbidden:
                failure_categories.add("reserved_field_leak")
                failures.extend(forbidden)
            if response.text != case["expected_text"]:
                failure_categories.add("response_normalization")
                failures.append("normalized response text did not match")
            if response.finish_reason != case["expected_finish_reason"]:
                failure_categories.add("response_normalization")
                failures.append("normalized finish reason did not match")
            seeded_results.append(not failures)

        results.append(
            {
                "id": case["id"],
                "seed": seed,
                "runs": len(seeded_results),
                "success_rate": sum(seeded_results) / len(seeded_results),
                "variance": statistics.pvariance([1.0 if ok else 0.0 for ok in seeded_results]),
                "latency_ms": None,
                "cost_usd": None,
                "failure_categories": sorted(failure_categories),
                "status": "passed" if all(seeded_results) else "failed",
            }
        )

    return results


def main() -> int:
    threshold = 1.0
    if len(sys.argv) > 1:
        try:
            threshold = float(sys.argv[1])
        except ValueError:
            print("threshold must be a number", file=sys.stderr)
            return 2
    results = run_evaluations()
    passed = sum(result["status"] == "passed" for result in results)
    total = len(results)
    success_rate = passed / total if total else 0.0
    print(
        json.dumps(
            {
                "passed": passed,
                "total": total,
                "threshold": threshold,
                "success_rate": success_rate,
                "cases": results,
            },
            indent=2,
        )
    )
    return 0 if success_rate >= threshold else 1


if __name__ == "__main__":
    raise SystemExit(main())
