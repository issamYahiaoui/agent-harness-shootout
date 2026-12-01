"""Fail if any commit subject in a range is not a conventional commit (STANDARDS 4.14).

uv run python scripts/check_commits.py origin/main..HEAD
"""

import re
import subprocess
import sys

TYPES = "build|chore|ci|docs|feat|fix|perf|refactor|revert|style|test"
PATTERN = re.compile(rf"^(?:{TYPES})(?:\([a-z0-9][a-z0-9-]*\))?!?: \S.{{0,98}}$")
# Merge commits are skipped (`--no-merges`), including GitHub's synthetic pull request merge.
ALLOWED = re.compile(r"^Seed spec")


def bad_subjects(subjects: list[str]) -> list[str]:
    return [s for s in subjects if not PATTERN.match(s) and not ALLOWED.match(s)]


def main() -> None:
    revision_range = sys.argv[1] if len(sys.argv) > 1 else "origin/main..HEAD"
    log = subprocess.run(
        ["git", "log", "--no-merges", "--format=%s", revision_range],
        capture_output=True,
        text=True,
        check=True,
    )
    bad = bad_subjects(log.stdout.splitlines())
    if bad:
        sys.exit("not conventional commits:\n" + "\n".join(f"  {s}" for s in bad))
    print(f"commit messages ok ({revision_range})")


if __name__ == "__main__":
    main()
