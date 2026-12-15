"""The browser matcher is tested against fixtures made by the Python matcher: keep the fixtures from going stale."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _script() -> object:
    spec = importlib.util.spec_from_file_location("export_taxonomy", ROOT / "scripts" / "export_taxonomy.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["export_taxonomy"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_corpus_fixture_is_current() -> None:
    mod = _script()
    assert json.loads((ROOT / "tests/fixtures/matcher_corpus.json").read_text()) == mod.build()  # type: ignore[attr-defined]


def test_web_taxonomy_json_is_current() -> None:
    import yaml

    from radar.skills import TAXONOMY_PATH

    assert json.loads((ROOT / "web/lib/taxonomy.json").read_text()) == yaml.safe_load(TAXONOMY_PATH.read_text())
