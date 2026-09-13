"""Drift check: the checked-in `fixtures/demo/` tree is what the versioned generator writes.

This compares the generator with its own output, so it detects an edited fixture file or a
changed generator, never a wrong value; the expected values of the tree are pinned by hand
in `test_fixture_reference_examples.py` and `test_demo_fixture_manifest.py`.
"""

import importlib.util
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "fixtures" / "demo"
GENERATOR = ROOT / "scripts" / "generate_demo_fixtures.py"


def _load_generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location("generate_demo_fixtures", GENERATOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tree(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and path.name != "README.md"
    }


def test_regeneration_reproduces_the_checked_in_tree_byte_for_byte(tmp_path: Path) -> None:
    generator = _load_generator()
    generator.generate(tmp_path / "demo")
    generated = _tree(tmp_path / "demo")
    committed = _tree(FIXTURE_DIR)
    assert sorted(generated) == sorted(committed)
    different = [name for name in committed if generated[name] != committed[name]]
    assert different == []


def test_generation_is_deterministic_across_two_runs(tmp_path: Path) -> None:
    generator = _load_generator()
    generator.generate(tmp_path / "one")
    generator.generate(tmp_path / "two")
    assert _tree(tmp_path / "one") == _tree(tmp_path / "two")
