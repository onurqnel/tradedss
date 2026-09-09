"""Validate local manifests and schema syntax without running application logic."""

import json
import tomllib
from pathlib import Path

from jsonschema import Draft202012Validator
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet

TOML_PATHS = ("pyproject.toml", "uv.lock")
JSON_PATHS = (".claude/settings.json",)


def main() -> None:
    """Parse checked-in configuration only; make no network or database calls."""
    root = Path(__file__).resolve().parents[1]
    for relative_path in TOML_PATHS:
        with (root / relative_path).open("rb") as manifest_file:
            tomllib.load(manifest_file)

    for relative_path in JSON_PATHS:
        settings = json.loads((root / relative_path).read_text(encoding="utf-8"))
        if not isinstance(settings, dict):
            raise SystemExit(f"{relative_path}: expected a JSON object at the top level")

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
        f"Validated {len(TOML_PATHS)} TOML file(s), {len(JSON_PATHS)} JSON settings file(s), "
        f"dependency declarations, and {len(schema_paths)} JSON schema(s)."
    )


if __name__ == "__main__":
    main()
