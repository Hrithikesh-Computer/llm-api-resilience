from __future__ import annotations

import json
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
        transport = FakeTransport()
        client = InHouseChatAdapter(transport, registry, case["alias"])
        response = client.generate(CanonicalRequest(**case["request"]))
        payload = transport.calls[-1]["payload"]

        failures = [
            f"payload field {key!r} did not match"
            for key, expected in case["expected_payload"].items()
            if payload.get(key) != expected
        ]
        failures.extend(
            f"forbidden payload field {key!r} was present"
            for key in case["absent_payload_fields"]
            if key in payload
        )
        if response.text != case["expected_text"]:
            failures.append("normalized response text did not match")
        if response.finish_reason != case["expected_finish_reason"]:
            failures.append("normalized finish reason did not match")

        results.append(
            {
                "id": case["id"],
                "status": "passed" if not failures else "failed",
                "failures": failures,
            }
        )

    return results


def main() -> int:
    results = run_evaluations()
    passed = sum(result["status"] == "passed" for result in results)
    total = len(results)
    print(
        json.dumps(
            {
                "passed": passed,
                "total": total,
                "success_rate": passed / total if total else 0.0,
                "cases": results,
            },
            indent=2,
        )
    )
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
