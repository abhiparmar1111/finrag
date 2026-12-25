"""Which code produced a result: the git revision recorded in every results file."""

import subprocess


def git_revision() -> str:
    """Short commit hash, with '-dirty' if there are uncommitted or untracked changes."""
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    dirty = subprocess.run(
        ["git", "status", "--porcelain"], capture_output=True, text=True, check=True
    ).stdout.strip()
    return f"{commit}-dirty" if dirty else commit
