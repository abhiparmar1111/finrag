"""Guards on the container build: no secrets or data in the image, no root at runtime."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def lines(name: str) -> list[str]:
    text = (ROOT / name).read_text(encoding="utf-8")
    return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]


def test_secrets_and_data_never_enter_the_build_context() -> None:
    ignored = lines(".dockerignore")
    for pattern in (".env", ".env.*", "data/", "results/", "build/", ".git/"):
        assert pattern in ignored


def test_the_runtime_stage_runs_as_a_non_root_user() -> None:
    runtime = "\n".join(lines("Dockerfile")).split("AS runtime", 1)[1]
    users = [line.split()[1] for line in runtime.splitlines() if line.startswith("USER ")]
    assert users and users[-1] not in ("root", "0")
