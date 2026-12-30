"""Copying a collection into local mode keeps the config, the vectors and the payloads."""

import importlib.util
from pathlib import Path

from qdrant_client import QdrantClient, models

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "export_local_index.py"
spec = importlib.util.spec_from_file_location("export_local_index", SCRIPT)
assert spec and spec.loader
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)


def test_copy_keeps_config_vectors_and_payloads(tmp_path: Path) -> None:
    source = QdrantClient(":memory:")
    source.create_collection(
        "c",
        vectors_config={"dense": models.VectorParams(size=3, distance=models.Distance.COSINE)},
        sparse_vectors_config={"sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)},
    )
    source.upsert(
        "c",
        points=[
            models.PointStruct(
                id=i,
                vector={
                    "dense": [1.0, float(i), 0.5],
                    "sparse": models.SparseVector(indices=[i], values=[1.0]),
                },
                payload={"doc_name": f"DOC_{i}", "page": i},
            )
            for i in range(1, 1201)  # more than one scroll batch
        ],
    )
    target = QdrantClient(path=str(tmp_path / "qdrant"))

    assert export.copy_collection(source, target, "c") == 1200

    params = target.get_collection("c").config.params
    assert params.sparse_vectors and params.sparse_vectors["sparse"].modifier == models.Modifier.IDF
    point = target.retrieve("c", [7], with_vectors=True)[0]
    assert point.payload == {"doc_name": "DOC_7", "page": 7}
    assert isinstance(point.vector, dict) and set(point.vector) == {"dense", "sparse"}
    hits = target.query_points("c", query=[1.0, 7.0, 0.5], using="dense", limit=1).points
    assert hits[0].id == 7
    target.close()
    source.close()
