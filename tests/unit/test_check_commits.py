import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "check_commits", Path(__file__).resolve().parents[2] / "scripts" / "check_commits.py"
)
assert spec
assert spec.loader
check_commits = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_commits)


def test_accepts_conventional_and_merge_subjects() -> None:
    good = ["feat(api): add leaderboard", "fix!: drop field", "Merge branch 'main' into build"]
    assert check_commits.bad_subjects(good) == []


def test_rejects_other_subjects() -> None:
    assert check_commits.bad_subjects(["Update stuff", "feat:missing space"]) == [
        "Update stuff",
        "feat:missing space",
    ]
