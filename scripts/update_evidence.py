from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "docs" / "EVIDENCE.md"
START = "<!-- evidence-status:start -->"
END = "<!-- evidence-status:end -->"


def run(
    command: list[str], env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    print(f"$ {' '.join(command)}")
    print(result.stdout, end="" if result.stdout.endswith("\n") else "\n")
    return result


def failure_detail(result: subprocess.CompletedProcess[str]) -> str:
    vulnerability_summary = re.search(
        r"Found \d+ known vulnerabilities? in \d+ packages?",
        result.stdout,
    )
    if vulnerability_summary:
        return vulnerability_summary.group(0)
    diagnostic_summary = re.search(r"Found \d+ errors?\.", result.stdout)
    if diagnostic_summary:
        return diagnostic_summary.group(0)
    return f"exit {result.returncode}"


def main() -> int:
    python = sys.executable
    with tempfile.TemporaryDirectory(prefix="evidence-") as temp_dir:
        coverage_path = Path(temp_dir) / "coverage.json"
        env = os.environ.copy()
        env["COVERAGE_FILE"] = str(Path(temp_dir) / ".coverage")
        pytest = [python, "-m", "pytest"]
        coverage_enabled = importlib.util.find_spec("pytest_cov") is not None
        if coverage_enabled:
            pytest.extend(["--cov=.", f"--cov-report=json:{coverage_path}"])
        test_result = run(pytest, env)

        summary_pattern = re.compile(
            r"\b(?:passed|failed|error|errors|skipped|xfailed|xpassed)\b"
        )
        test_summary = next(
            (
                line.strip().strip("= ")
                for line in reversed(test_result.stdout.splitlines())
                if summary_pattern.search(line)
            ),
            f"no pytest summary (exit {test_result.returncode})",
        )
        if test_result.returncode:
            test_status = (
                f"FAIL (exit {test_result.returncode}; {test_summary})"
            )
        else:
            test_status = test_summary

        if coverage_enabled and coverage_path.exists():
            coverage_data = json.loads(coverage_path.read_text(encoding="utf-8"))
            coverage_status = (
                f"{coverage_data['totals']['percent_covered']:.2f}% statement coverage"
            )
        elif coverage_enabled:
            coverage_status = "not reported (pytest or coverage failed)"
        else:
            coverage_status = "not configured (pytest-cov unavailable)"

        if importlib.util.find_spec("ruff") is None:
            lint_status = "not configured (Ruff unavailable)"
            lint_result = None
        else:
            lint_result = run([python, "-m", "ruff", "check", "."])
            lint_status = (
                "PASS"
                if lint_result.returncode == 0
                else f"FAIL (exit {lint_result.returncode})"
            )

        if importlib.util.find_spec("pip_audit") is None:
            audit_status = "not configured (pip-audit unavailable)"
            audit_result = None
        else:
            audit_result = run([python, "-m", "pip_audit"])
            audit_status = "PASS"
            if audit_result.returncode:
                audit_status = (
                    f"FAIL ({failure_detail(audit_result)})"
                )

    rows = [
        "| Check | Result | Last verified |",
        "|---|---|---|",
        f"| Tests | {test_status} | {date.today().isoformat()} |",
        f"| Coverage | {coverage_status} | {date.today().isoformat()} |",
        f"| Ruff | {lint_status} | {date.today().isoformat()} |",
        f"| Dependency audit | {audit_status} | {date.today().isoformat()} |",
    ]
    document = LEDGER.read_text(encoding="utf-8")
    start = document.index(START) + len(START)
    end = document.index(END, start)
    updated = document[:start] + "\n" + "\n".join(rows) + "\n" + document[end:]
    LEDGER.write_text(updated, encoding="utf-8", newline="\n")

    failures = [test_result.returncode != 0]
    if lint_result is not None:
        failures.append(lint_result.returncode != 0)
    if audit_result is not None:
        failures.append(audit_result.returncode != 0)
    return 1 if any(failures) else 0


if __name__ == "__main__":
    raise SystemExit(main())
