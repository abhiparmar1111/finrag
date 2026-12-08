"""Read and write JSON Lines files of Pydantic models."""

from collections.abc import Iterable
from pathlib import Path

from pydantic import BaseModel, ValidationError


def read_jsonl[ModelT: BaseModel](path: Path, model: type[ModelT]) -> list[ModelT]:
    """Read a JSONL file, validating each non-empty line as `model`."""
    records: list[ModelT] = []
    with path.open(encoding="utf-8") as file:
        for line_no, line in enumerate(file, start=1):
            if not line.strip():
                continue
            try:
                records.append(model.model_validate_json(line))
            except ValidationError as exc:
                raise ValueError(f"{path}:{line_no}: invalid {model.__name__} record") from exc
    return records


def append_jsonl(path: Path, records: Iterable[BaseModel]) -> int:
    """Append records to a JSONL file (created if missing). Return how many were written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("a", encoding="utf-8") as file:
        for record in records:
            file.write(record.model_dump_json() + "\n")
            count += 1
    return count


def write_jsonl(path: Path, records: Iterable[BaseModel]) -> int:
    """Write records to `path` atomically via a .part file. Return how many were written."""
    tmp = path.with_name(path.name + ".part")
    tmp.unlink(missing_ok=True)
    count = append_jsonl(tmp, records)
    tmp.replace(path)
    return count
