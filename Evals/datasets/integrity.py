"""Dataset integrity verification.

Two layers:
1. File-level: SHA-256 fingerprints of every dataset/* file, stored in
   datasets/integrity_manifest.json. `verify_files()` detects any
   modification of the read-only originals.
2. Record-level: the intents loader already validates ids, labels
   (expect keys) and detects missing/duplicate examples — callers should
   assert report.malformed == [] and report.valid == report.total.

The manifest is generated once (`python -m Evals.run_evals --update-manifest`)
and committed; later runs verify against it. If the manifest is absent,
verification reports 'no baseline' rather than silently passing.
"""

import hashlib
import json
from pathlib import Path

from ..config import DATASET_DIR, MANIFEST_PATH

DATASET_GLOBS = ("*.json", "*.csv", "*.md")


def _fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_manifest(dataset_dir: Path = DATASET_DIR) -> dict:
    files = {}
    for pattern in DATASET_GLOBS:
        for p in sorted(dataset_dir.glob(pattern)):
            files[p.name] = {"sha256": _fingerprint(p), "size": p.stat().st_size}
    return {"dataset_dir": str(dataset_dir), "files": files}


def write_manifest(path: Path = MANIFEST_PATH,
                   dataset_dir: Path = DATASET_DIR) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_manifest(dataset_dir), indent=2))
    return path


def verify_files(manifest_path: Path = MANIFEST_PATH,
                 dataset_dir: Path = DATASET_DIR) -> dict:
    """Compare current dataset files against the stored manifest."""
    if not manifest_path.exists():
        return {"verified": False, "reason": "no baseline manifest",
                "manifest": str(manifest_path)}
    baseline = json.loads(manifest_path.read_text(encoding="utf-8"))
    current = build_manifest(dataset_dir)["files"]
    expected = baseline.get("files", {})

    modified = sorted(
        name for name, meta in expected.items()
        if name in current and current[name]["sha256"] != meta["sha256"]
    )
    missing = sorted(set(expected) - set(current))
    added = sorted(set(current) - set(expected))

    return {
        "verified": not (modified or missing),
        "modified": modified,
        "missing": missing,
        "added": added,
        "checked": len(expected),
    }
