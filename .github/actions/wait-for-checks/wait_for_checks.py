#!/usr/bin/env python3
"""Wait until named GitHub check runs on a commit have succeeded.

Used by the Sayagaki reusable workflow so hosted review does not start until
lint and unit tests are green. No third-party actions, no pip.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

SUCCESS_CONCLUSIONS = frozenset({"success"})
SELF_NAMES = frozenset(
    {
        "wait for lint and tests",
        "wait_for_ci",
        "wait-for-ci",
    }
)


@dataclass(frozen=True)
class CheckRun:
    id: int
    name: str
    status: str
    conclusion: str | None


def parse_names(raw: str) -> list[str]:
    """Split comma-separated check titles without breaking matrix suffixes.

    GitHub names matrix jobs ``test (ubuntu-latest, 1.24)``. A naive
    ``str.split(",")`` waits for titles that never exist.
    """
    names: list[str] = []
    seen: set[str] = set()
    buf: list[str] = []
    depth = 0
    for ch in raw:
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth = max(depth - 1, 0)
            buf.append(ch)
        elif ch == "," and depth == 0:
            name = "".join(buf).strip()
            buf = []
            if name and name not in seen:
                seen.add(name)
                names.append(name)
        else:
            buf.append(ch)
    name = "".join(buf).strip()
    if name and name not in seen:
        names.append(name)
    return names


def is_self_check(name: str) -> bool:
    lowered = name.lower()
    if "sayagaki" in lowered:
        return True
    job = lowered.split(" / ", 1)[-1]
    return job in SELF_NAMES or lowered in SELF_NAMES


def name_matches(check_name: str, required: str) -> bool:
    if check_name == required:
        return True
    if " / " in check_name and check_name.split(" / ", 1)[1] == required:
        return True
    return False


def latest_for_required(runs: list[CheckRun], required: str) -> CheckRun | None:
    matches = [
        run
        for run in runs
        if name_matches(run.name, required) and not is_self_check(run.name)
    ]
    if not matches:
        return None
    return max(matches, key=lambda run: run.id)


def evaluate(
    required: list[str], runs: list[CheckRun]
) -> tuple[list[str], list[str], list[str]]:
    passed: list[str] = []
    failed: list[str] = []
    pending: list[str] = []
    for name in required:
        latest = latest_for_required(runs, name)
        if latest is None:
            pending.append(name)
            continue
        if latest.status != "completed":
            pending.append(name)
            continue
        conclusion = latest.conclusion or ""
        if conclusion in SUCCESS_CONCLUSIONS:
            passed.append(name)
        else:
            failed.append(f"{name} ({conclusion or latest.status})")
    return passed, failed, pending


def _request_json(url: str, token: str) -> tuple[object, str | None]:
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "DataKnifeAI-wait-for-checks",
    }
    last_error: BaseException | None = None
    for attempt in range(4):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                link = resp.headers.get("Link")
                return body, link
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            last_error = exc
            if exc.code in {429, 500, 502, 503, 504} and attempt < 3:
                time.sleep(2**attempt)
                continue
            raise SystemExit(f"GitHub API {exc.code} for {url}: {detail}") from exc
    raise SystemExit(f"GitHub API failed for {url}: {last_error}")


def _next_link(link_header: str | None) -> str | None:
    if not link_header:
        return None
    for part in link_header.split(","):
        if 'rel="next"' in part:
            start = part.find("<")
            end = part.find(">")
            if start != -1 and end != -1:
                return part[start + 1 : end]
    return None


def fetch_check_runs(repo: str, sha: str, token: str) -> list[CheckRun]:
    encoded_sha = urllib.parse.quote(sha, safe="")
    url: str | None = (
        f"https://api.github.com/repos/{repo}/commits/{encoded_sha}/check-runs"
        "?per_page=100"
    )
    runs: list[CheckRun] = []
    while url:
        payload, link = _request_json(url, token)
        if not isinstance(payload, dict):
            raise SystemExit(f"unexpected check-runs payload: {type(payload)}")
        for item in payload.get("check_runs") or []:
            runs.append(
                CheckRun(
                    id=int(item["id"]),
                    name=str(item["name"]),
                    status=str(item.get("status") or ""),
                    conclusion=item.get("conclusion"),
                )
            )
        url = _next_link(link)
    return runs


def wait(
    *,
    required: list[str],
    repo: str,
    sha: str,
    token: str,
    timeout_seconds: int,
    appear_seconds: int,
    poll_seconds: int,
    sleep=time.sleep,
    fetch=fetch_check_runs,
    now=time.monotonic,
) -> int:
    if not required:
        print("wait_for is empty; skipping")
        return 0
    deadline = now() + timeout_seconds
    appear_deadline = now() + appear_seconds
    seen_any = False
    while True:
        runs = fetch(repo, sha, token)
        visible = [run.name for run in runs if not is_self_check(run.name)]
        passed, failed, pending = evaluate(required, runs)
        if any(latest_for_required(runs, name) is not None for name in required):
            seen_any = True
        if failed:
            print(
                "required checks failed: "
                + ", ".join(failed)
                + (f"; seen={visible}" if visible else "")
            )
            return 1
        if not pending:
            print("required checks passed: " + ", ".join(passed))
            return 0
        remaining = deadline - now()
        if remaining <= 0:
            print(
                "timed out waiting for checks: "
                + ", ".join(pending)
                + f"; seen={visible}"
            )
            return 1
        if not seen_any and now() >= appear_deadline:
            print(
                "required checks never appeared: "
                + ", ".join(pending)
                + f"; seen={visible}. "
                "Use the job name from `gh pr checks`."
            )
            return 1
        print(
            "waiting on "
            + ", ".join(pending)
            + (f" (seen={visible})" if visible else "")
        )
        sleep(min(poll_seconds, max(1, int(remaining))))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait-for", default=os.environ.get("WAIT_FOR", ""))
    parser.add_argument("--sha", default=os.environ.get("SHA", ""))
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=int(os.environ.get("TIMEOUT_SECONDS", "1800")),
    )
    parser.add_argument(
        "--appear-seconds",
        type=int,
        default=int(os.environ.get("APPEAR_SECONDS", "600")),
    )
    parser.add_argument(
        "--poll-seconds",
        type=int,
        default=int(os.environ.get("POLL_SECONDS", "15")),
    )
    args = parser.parse_args(argv)
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    required = parse_names(args.wait_for)
    if not required:
        print("wait_for is empty; skipping")
        return 0
    if not args.sha or not args.repo or not token:
        print("SHA, GITHUB_REPOSITORY, and GH_TOKEN/GITHUB_TOKEN are required")
        return 1
    return wait(
        required=required,
        repo=args.repo,
        sha=args.sha,
        token=token,
        timeout_seconds=args.timeout_seconds,
        appear_seconds=args.appear_seconds,
        poll_seconds=args.poll_seconds,
    )


if __name__ == "__main__":
    raise SystemExit(main())
