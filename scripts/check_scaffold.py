"""Validate local manifests and schema syntax without running application logic."""

import json
import tomllib
from pathlib import Path

from jsonschema import Draft202012Validator
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet


def main() -> None:
    """Parse checked-in configuration only; make no network or database calls."""
    root = Path(__file__).resolve().parents[1]
    for relative_path in ("pyproject.toml", "uv.lock", ".codex/config.toml"):
        with (root / relative_path).open("rb") as manifest_file:
            tomllib.load(manifest_file)

    with (root / "pyproject.toml").open("rb") as project_file:
        project = tomllib.load(project_file)
    SpecifierSet(project["project"]["requires-python"])
    dependencies = list(project["project"]["dependencies"])
    dependencies.extend(project["build-system"]["requires"])
    for group in project["dependency-groups"].values():
        dependencies.extend(group)
    for dependency in dependencies:
        Requirement(dependency)

    schema_paths = sorted((root / "schemas").glob("*.schema.json"))
    for schema_path in schema_paths:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)

    print(
        f"Validated 3 TOML files, dependency declarations, and {len(schema_paths)} JSON schema(s)."
    )


if __name__ == "__main__":
    main()
