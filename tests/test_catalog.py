"""Catalog contract: short names, stable job titles, aliases still resolve."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"
GL = ROOT / "gitlab"

CANONICAL = (
    "go.yml",
    "python.yml",
    "rust.yml",
    "node.yml",
    "yaml.yml",
    "mirror.yml",
    "review.yml",
    "lint-k8s.yml",
    "lint-gitlab-ci.yml",
    "sayagaki-review.yml",
    "ci.yml",
)

# Copies, not nested uses: extra wrapping would change check titles.
COPIES = {
    "reusable-gitlab-mirror-push.yml",
    "reusable-lint-gitlab-ci.yml",
    "reusable-game-server-ci.yml",
}
ALIASES = {
    "reusable-sayagaki-review.yml": "sayagaki-review.yml",
    "review.yml": "sayagaki-review.yml",
}
LEGACY = {
    "reusable-game-server-mirror.yml",
    "reusable-game-server-security.yml",
}


def test_canonical_files_exist() -> None:
    missing = [name for name in CANONICAL if not (WF / name).is_file()]
    assert not missing, missing
    assert (GL / "publish.yml").is_file()
    assert (GL / "deploy.yml").is_file()


def test_aliases_call_canonical() -> None:
    for alias, target in ALIASES.items():
        text = (WF / alias).read_text(encoding="utf-8")
        relative = f"uses: ./.github/workflows/{target}"
        pinned = f".github/workflows/{target}@main"
        assert relative in text or pinned in text, f"{alias} must call {target}"


def test_language_jobs_named_lint_and_test() -> None:
    for name in ("go.yml", "python.yml", "rust.yml", "node.yml"):
        text = (WF / name).read_text(encoding="utf-8")
        assert "name: lint\n" in text, name
        assert "name: test\n" in text, name


def test_go_and_node_have_build() -> None:
    for name in ("go.yml", "node.yml"):
        text = (WF / name).read_text(encoding="utf-8")
        assert "name: build\n" in text, name
    rust = (WF / "rust.yml").read_text(encoding="utf-8")
    python = (WF / "python.yml").read_text(encoding="utf-8")
    assert "name: build\n" not in rust
    assert "name: build\n" not in python


def test_gitlab_jobs() -> None:
    publish = (GL / "publish.yml").read_text(encoding="utf-8")
    deploy = (GL / "deploy.yml").read_text(encoding="utf-8")
    assert publish.lstrip().startswith("publish:") or "\npublish:" in publish
    assert deploy.lstrip().startswith("deploy:") or "\ndeploy:" in deploy
    assert "moby/buildkit:rootless" in publish
    assert "kubectl" in deploy
    assert "IMAGE_NAME" in publish and "IMAGE_NAME" in deploy


def test_sayagaki_implementation_stays_in_canonical_file() -> None:
    text = (WF / "sayagaki-review.yml").read_text(encoding="utf-8")
    assert "run:" not in text
    assert "actions/sayagaki-review@main" in text
    assert "wait-for-checks@main" in text


def test_copies_keep_inline_jobs() -> None:
    for name in COPIES:
        text = (WF / name).read_text(encoding="utf-8")
        assert "uses: ./.github/workflows/" not in text, name
        assert (WF / name).is_file()


def test_no_new_reusable_prefix_on_language_files() -> None:
    known = set(ALIASES) | LEGACY | COPIES
    for path in WF.glob("*.yml"):
        if path.name.startswith("reusable-"):
            assert path.name in known, path.name


if __name__ == "__main__":
    tests = [fn for name, fn in globals().items() if name.startswith("test_")]
    failed = 0
    for fn in tests:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 — catalog runner prints then exits
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}")
        else:
            print(f"ok   {fn.__name__}")
    raise SystemExit(failed)
