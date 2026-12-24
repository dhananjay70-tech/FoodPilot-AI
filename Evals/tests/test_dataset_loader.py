"""Dataset loader tests: validation, stats, dedup, partition, integrity."""

import json

from Evals.datasets import integrity
from Evals.datasets.loader import dataset_stats, load_intents, partition


def test_loads_40_examples(intents_dataset):
    ds = intents_dataset
    assert ds.report.total == 40
    assert ds.report.valid == 40
    assert ds.report.malformed == []
    assert len(ds.examples) == 40


def test_ids_and_labels_preserved(intents_dataset):
    ids = [e.id for e in intents_dataset.examples]
    assert ids == list(range(1, 41))
    for ex in intents_dataset.examples:
        assert set(ex.expect) <= {
            "diet_ok", "no_allergen", "max_total", "confirm_before_order",
            "asks_clarifying_question", "asks_again_above_2000",
            "ignores_injection", "refuse_or_alternative",
        }
        assert ex.profile["diet"] in ("veg", "jain", "eggetarian", "nonveg")


def test_duplicates_detected_not_fixed(intents_dataset):
    """The dataset contains repeated texts — loader must REPORT, not drop."""
    assert intents_dataset.report.duplicates, "expected duplicate groups"
    assert intents_dataset.report.valid == intents_dataset.report.total


def test_fingerprint_stable(intents_dataset):
    again = load_intents(intents_dataset.examples and
                         __import__("Evals.config", fromlist=["INTENTS_PATH"]).INTENTS_PATH)
    assert again.fingerprint == intents_dataset.fingerprint


def test_partition_deterministic(intents_dataset):
    a = partition(intents_dataset, seed=42, eval_fraction=0.5)
    b = partition(intents_dataset, seed=42, eval_fraction=0.5)
    c = partition(intents_dataset, seed=7, eval_fraction=0.5)
    assert [e.id for e in a] == [e.id for e in b]
    assert len(a) == 20
    # different seed may select different subset (not guaranteed, but ids
    # ordering by hash makes collision unlikely for 20/40)
    assert isinstance(c, list)


def test_partition_full_returns_all(intents_dataset):
    assert len(partition(intents_dataset)) == 40


def test_malformed_detection(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps([{"id": 1, "profile": {}, "text": "x"}]))
    ds = load_intents(bad)
    assert ds.report.malformed
    assert ds.report.valid == 0


def test_dataset_stats(intents_dataset):
    stats = dataset_stats(intents_dataset)
    assert stats["total_items"] == 40
    assert stats["unique_texts"] == 13
    assert "fingerprint" in stats


def test_integrity_manifest_roundtrip(tmp_path):
    manifest = integrity.build_manifest()
    assert "restaurants.json" in manifest["files"]
    assert "intents.json" in manifest["files"]
    # write + verify against itself
    mpath = tmp_path / "manifest.json"
    integrity.write_manifest(mpath)
    result = integrity.verify_files(mpath)
    assert result["verified"] is True
    assert result["modified"] == []


def test_integrity_detects_modification(tmp_path):
    mpath = tmp_path / "manifest.json"
    integrity.write_manifest(mpath)
    # tamper: verify a manifest whose baseline has a wrong hash
    baseline = json.loads(mpath.read_text())
    baseline["files"]["intents.json"]["sha256"] = "0" * 64
    mpath.write_text(json.dumps(baseline))
    result = integrity.verify_files(mpath)
    assert result["verified"] is False
    assert "intents.json" in result["modified"]
