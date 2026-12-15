import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from email.message import EmailMessage
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sayagaki_ci import github_publish, github_review, right_lines_from_patch  # noqa: E402
from sayagaki_approval import finding_key  # noqa: E402


class FakeResponse:
    def __init__(self, payload: object, status: int = 200) -> None:
        self._payload = json.dumps(payload).encode("utf-8") if not isinstance(payload, bytes) else payload
        self.status = status

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


class CliTests(unittest.TestCase):
    def test_check_config_runs_under_python_safe_path(self) -> None:
        env = os.environ.copy()
        env.pop("SAYAGAKI_URL", None)
        env.pop("SAYAGAKI_API_TOKEN", None)
        completed = subprocess.run(
            [
                sys.executable,
                "-P",
                str(Path(__file__).resolve().parent / "sayagaki_ci.py"),
                "check-config",
            ],
            check=False,
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(completed.returncode, 1)
        self.assertIn("SAYAGAKI_URL", completed.stdout)
        self.assertNotIn("ModuleNotFoundError", completed.stderr)


class PublishTests(unittest.TestCase):
    def test_skips_missing_payload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["REVIEW_JSON"] = str(Path(tmp) / "missing.json")
            self.assertEqual(github_publish(), 0)

    def test_skips_error_verdict(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review.json"
            path.write_text(
                '{"verdict":"error","summary":"lost race","findings":[{"blocking":true,"title":"x"}]}',
                encoding="utf-8",
            )
            os.environ["REVIEW_JSON"] = str(path)
            self.assertEqual(github_publish(), 0)

    def test_resolves_threads_from_app_bot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review.json"
            path.write_text(
                json.dumps(
                    {
                        "verdict": "comment",
                        "summary": "No blocking findings.",
                        "head_sha": "deadbeef",
                        "findings": [],
                    }
                ),
                encoding="utf-8",
            )
            calls: list[tuple[str, str, dict | None]] = []

            def fake_urlopen(request, timeout=60):
                url = request.full_url
                payload = json.loads(request.data.decode("utf-8")) if request.data else None
                calls.append((request.get_method(), url, payload))
                if url.endswith("/files?per_page=100&page=1"):
                    return FakeResponse([])
                if url.endswith("/graphql") and payload and "reviewThreads" in payload["query"]:
                    return FakeResponse(
                        {
                            "data": {
                                "repository": {
                                    "pullRequest": {
                                        "reviewThreads": {
                                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                                            "nodes": [
                                                {
                                                    "id": "THREAD_OLD",
                                                    "isResolved": False,
                                                    "comments": {
                                                        "nodes": [
                                                            {
                                                                "author": {
                                                                    "login": "dkai-sayagaki[bot]"
                                                                },
                                                                "body": "old\n<!-- sayagaki:fp-old -->\n",
                                                            }
                                                        ]
                                                    },
                                                }
                                            ],
                                        }
                                    }
                                }
                            }
                        }
                    )
                if url.endswith("/reviews"):
                    return FakeResponse({"id": 1})
                if url.endswith("/graphql"):
                    return FakeResponse(
                        {"data": {"resolveReviewThread": {"thread": {"isResolved": True}}}}
                    )
                raise AssertionError(url)

            os.environ["REVIEW_JSON"] = str(path)
            os.environ["GITHUB_REPOSITORY"] = "DataKnifeAI/sayagaki"
            os.environ["GH_TOKEN"] = "token"
            os.environ["PR_NUMBER"] = "13"
            os.environ["PR_HEAD_SHA"] = "deadbeef"
            with patch("sayagaki_ci.urllib.request.urlopen", fake_urlopen):
                self.assertEqual(github_publish(), 0)
            resolved = [
                item[2]
                for item in calls
                if item[1].endswith("/graphql")
                and item[2]
                and "resolveReviewThread" in item[2]["query"]
            ]
            self.assertEqual(resolved[0]["variables"]["id"], "THREAD_OLD")

    def test_right_lines_from_patch(self) -> None:
        patch_text = "@@ -1,2 +1,2 @@\n keep\n+added\n"
        self.assertEqual(right_lines_from_patch(patch_text), {1, 2})

    def test_finding_key_prefers_fingerprint(self) -> None:
        self.assertEqual(finding_key({"fingerprint": "abc", "path": "a.py"}), "abc")


class ReviewTests(unittest.TestCase):
    def test_request_changes_is_success(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            review_path = Path(tmp) / "review.json"
            os.environ["REVIEW_JSON"] = str(review_path)
            os.environ["SAYAGAKI_URL"] = "http://sayagaki.example"
            os.environ["SAYAGAKI_API_TOKEN"] = "token"
            os.environ["HEAD_SHA"] = "abc123"
            os.environ["BASE_REF"] = "main"
            os.environ["GITHUB_WORKSPACE"] = str(repo)
            os.environ["AGAIN"] = "false"
            os.environ.pop("PR_HEAD_SHA", None)
            os.environ.pop("PR_NUMBER", None)

            def fake_git(*args: str) -> str:
                if args[:2] == ("rev-parse", "HEAD"):
                    return "abc123"
                if args[0] == "fetch":
                    return ""
                if args[0] == "diff":
                    return "diff --git a/x b/x\n"
                raise AssertionError(args)

            def fake_urlopen(request, timeout=180):
                self.assertTrue(request.full_url.endswith("/v1/review"))
                return FakeResponse(
                    {
                        "verdict": "request_changes",
                        "summary": "1 blocking finding.",
                        "head_sha": "abc123",
                        "findings": [{"blocking": True, "title": "x"}],
                    }
                )

            with (
                patch("sayagaki_ci._git", side_effect=fake_git),
                patch("sayagaki_ci.urllib.request.urlopen", fake_urlopen),
            ):
                self.assertEqual(github_review(), 0)
            data = json.loads(review_path.read_text(encoding="utf-8"))
            self.assertEqual(data["verdict"], "request_changes")

    def test_spend_cap_is_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            review_path = Path(tmp) / "review.json"
            os.environ["REVIEW_JSON"] = str(review_path)
            os.environ["SAYAGAKI_URL"] = "http://sayagaki.example"
            os.environ["SAYAGAKI_API_TOKEN"] = "token"
            os.environ["HEAD_SHA"] = "abc123"
            os.environ["BASE_REF"] = "main"
            os.environ["GITHUB_WORKSPACE"] = str(repo)
            os.environ.pop("PR_HEAD_SHA", None)
            os.environ.pop("PR_NUMBER", None)

            def fake_git(*args: str) -> str:
                if args[:2] == ("rev-parse", "HEAD"):
                    return "abc123"
                if args[0] == "fetch":
                    return ""
                if args[0] == "diff":
                    return "diff --git a/x b/x\n"
                raise AssertionError(args)

            def fake_urlopen(request, timeout=180):
                fp = BytesIO(json.dumps({"error": "Review skipped by the spend cap."}).encode())
                raise urllib.error.HTTPError(
                    request.full_url,
                    429,
                    "Too Many Requests",
                    EmailMessage(),
                    fp,
                )

            with (
                patch("sayagaki_ci._git", side_effect=fake_git),
                patch("sayagaki_ci.urllib.request.urlopen", fake_urlopen),
            ):
                self.assertEqual(github_review(), 0)
            data = json.loads(review_path.read_text(encoding="utf-8"))
            self.assertEqual(data["verdict"], "skipped")


if __name__ == "__main__":
    unittest.main()
