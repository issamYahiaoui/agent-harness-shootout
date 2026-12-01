import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "check_commits", Path(__file__).resolve().parents[2] / "scripts" / "check_commits.py"
)
assert spec
assert spec.loader
check_commits = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_commits)


def test_accepts_conventional_subjects() -> None:
    good = ["feat(api): add leaderboard", "fix!: drop field", "Seed spec"]
    assert check_commits.bad_subjects(good) == []


def test_rejects_other_subjects() -> None:
    assert check_commits.bad_subjects(["Update stuff", "feat:missing space"]) == [
        "Update stuff",
        "feat:missing space",
    ]


def test_skips_merge_commits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init", "-b", "main")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "test")
    git("commit", "--allow-empty", "-m", "Seed spec")
    git("checkout", "-b", "side")
    git("commit", "--allow-empty", "-m", "feat: side work")
    git("checkout", "main")
    git("commit", "--allow-empty", "-m", "fix: main work")
    git("merge", "--no-ff", "side", "-m", "Merge abc123 into def456")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["check_commits.py", "HEAD"])

    check_commits.main()
