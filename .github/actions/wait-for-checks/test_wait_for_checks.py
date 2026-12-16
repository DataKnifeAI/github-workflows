#!/usr/bin/env python3
from __future__ import annotations

import unittest

from wait_for_checks import (
    CheckRun,
    evaluate,
    is_self_check,
    name_matches,
    parse_names,
    wait,
)


class ParseNamesTests(unittest.TestCase):
    def test_splits_and_strips(self) -> None:
        self.assertEqual(
            parse_names(" cargo build --release , make verify,cargo build --release "),
            ["cargo build --release", "make verify"],
        )

    def test_keeps_commas_inside_matrix_suffix(self) -> None:
        self.assertEqual(
            parse_names(
                "test (ubuntu-latest, 1.23), test (ubuntu-latest, 1.24)"
            ),
            [
                "test (ubuntu-latest, 1.23)",
                "test (ubuntu-latest, 1.24)",
            ],
        )


class MatchTests(unittest.TestCase):
    def test_exact_and_workflow_prefix(self) -> None:
        self.assertTrue(name_matches("cargo build --release", "cargo build --release"))
        self.assertTrue(
            name_matches("CI / cargo build --release", "cargo build --release")
        )
        self.assertFalse(name_matches("npm test", "cargo build --release"))

    def test_ignores_sayagaki_and_gate(self) -> None:
        self.assertTrue(is_self_check("Sayagaki review"))
        self.assertTrue(is_self_check("Wait for lint and tests"))
        self.assertTrue(is_self_check("review / wait_for_ci"))
        self.assertFalse(is_self_check("cargo build --release"))
        self.assertFalse(is_self_check("review / review"))


class EvaluateTests(unittest.TestCase):
    def test_success_failure_pending(self) -> None:
        runs = [
            CheckRun(1, "cargo build --release", "completed", "success"),
            CheckRun(2, "npm test", "in_progress", None),
            CheckRun(3, "make verify", "completed", "failure"),
            CheckRun(4, "fmt", "completed", "skipped"),
        ]
        passed, failed, pending = evaluate(
            ["cargo build --release", "npm test", "make verify", "fmt"], runs
        )
        self.assertEqual(passed, ["cargo build --release"])
        self.assertEqual(failed, ["make verify (failure)", "fmt (skipped)"])
        self.assertEqual(pending, ["npm test"])

    def test_uses_latest_run_and_ignores_sayagaki(self) -> None:
        runs = [
            CheckRun(1, "cargo build --release", "completed", "failure"),
            CheckRun(9, "cargo build --release", "completed", "success"),
            CheckRun(3, "review / review", "in_progress", None),
        ]
        passed, failed, pending = evaluate(["cargo build --release"], runs)
        self.assertEqual(passed, ["cargo build --release"])
        self.assertEqual(failed, [])
        self.assertEqual(pending, [])


class WaitLoopTests(unittest.TestCase):
    def test_empty_required_is_success(self) -> None:
        self.assertEqual(
            wait(
                required=[],
                repo="DataKnifeAI/freya-api",
                sha="abc",
                token="t",
                timeout_seconds=10,
                appear_seconds=5,
                poll_seconds=1,
                sleep=lambda _s: None,
                fetch=lambda *_a: [],
                now=lambda: 0,
            ),
            0,
        )

    def test_failed_check_exits_1(self) -> None:
        def fetch(_repo: str, _sha: str, _token: str) -> list[CheckRun]:
            return [CheckRun(1, "make verify", "completed", "failure")]

        self.assertEqual(
            wait(
                required=["make verify"],
                repo="DataKnifeAI/sayagaki",
                sha="abc",
                token="t",
                timeout_seconds=10,
                appear_seconds=5,
                poll_seconds=1,
                sleep=lambda _s: None,
                fetch=fetch,
                now=lambda: 0,
            ),
            1,
        )

    def test_never_appeared_exits_1(self) -> None:
        ticks = iter([0, 0, 10, 600])

        def fetch(_repo: str, _sha: str, _token: str) -> list[CheckRun]:
            return [CheckRun(1, "unrelated lint", "completed", "success")]

        self.assertEqual(
            wait(
                required=["make verify"],
                repo="DataKnifeAI/sayagaki",
                sha="abc",
                token="t",
                timeout_seconds=1800,
                appear_seconds=600,
                poll_seconds=1,
                sleep=lambda _s: None,
                fetch=fetch,
                now=lambda: next(ticks),
            ),
            1,
        )


if __name__ == "__main__":
    unittest.main()
