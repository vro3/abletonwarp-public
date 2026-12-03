"""Shared release version and frozen-engine source checks."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def release_version(root=ROOT):
    settings = dict(line.split("=", 1) for line in (root / "mac/Version.xcconfig").read_text().splitlines() if "=" in line)
    settings = {key.strip(): value.strip() for key, value in settings.items()}
    return settings["MARKETING_VERSION"], settings["CURRENT_PROJECT_VERSION"]


def engine_sources(root=ROOT):
    # File-provider duplicates (e.g. "timing 2.py") are not Python modules.
    files = [p for p in (root / "scripts").glob("*.py") if p.stem.isidentifier()]
    files.append(root / "scripts/template.als")
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}


def check_engine_sources(engine, root=ROOT):
    manifest = Path(engine) / "_internal/engine-source.json"
    if not manifest.is_file() or json.loads(manifest.read_text()) != engine_sources(root):
        raise ValueError("Frozen engine does not match current source. Rebuild without --skip-engine before staging a release.")
