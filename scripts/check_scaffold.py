"""Validate local manifests and schema syntax without running application logic."""

import json
import tomllib
from pathlib import Path

from jsonschema import Draft202012Validator
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet

TOML_PATHS = ("pyproject.toml", "uv.lock")
JSON_PATHS = (".claude/settings.json",)
GIT_OUTPUT_DENY_RULES = (
    "Bash(git diff *--output*)",
    "Bash(git log *--output*)",
    "Bash(git show *--output*)",
)
# the owner-run scripts and the Vercel CLI: any command line naming them is refused
OWNER_ONLY_DENY_RULES = (
    "Bash(*fetch_alpaca*)",
    "Bash(*deploy_vercel*)",
    "Bash(vercel *)",
    "Bash(* vercel *)",
    "Bash(*vercel)",
)
PAYLOAD_PATHS = (
    ("fixtures/demo/manifest.json", "dataset-manifest.schema.json"),
    ("fixtures/demo/text/note-0001.claim.json", "extraction.schema.json"),
    ("fixtures/leader_reclaim/manifest.json", "dataset-manifest.schema.json"),
    ("fixtures/leader_reclaim/text/note-0001.claim.json", "extraction.schema.json"),
    ("fixtures/momentum_breakout/manifest.json", "dataset-manifest.schema.json"),
    ("fixtures/momentum_breakout/text/note-0001.claim.json", "extraction.schema.json"),
    ("setups/base_reclaim_v1.json", "setup.schema.json"),
    ("setups/leader_reclaim_v1.json", "setup.schema.json"),
    ("setups/momentum_breakout_v1.json", "setup.schema.json"),
    ("calendars/nyse-v1.json", "calendar.schema.json"),
)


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
        # Claude Code's built-in read-only set runs the read-only forms of git diff/log/show; a
        # wildcard allow would also approve their --output=<file> writes, and the deny rules stop
        # those writes whatever another settings scope allows.
        permissions = settings.get("permissions", {})
        wildcard_git = [
            rule
            for rule in permissions.get("allow", [])
            if rule.startswith(("Bash(git diff", "Bash(git log", "Bash(git show")) and "*" in rule
        ]
        if wildcard_git:
            raise SystemExit(f"{relative_path}: wildcard git allow rule(s) {wildcard_git} (#18)")
        denied = permissions.get("deny", [])
        missing_deny = [rule for rule in GIT_OUTPUT_DENY_RULES if rule not in denied]
        if missing_deny:
            raise SystemExit(f"{relative_path}: missing deny rule(s) {missing_deny} (#18)")
        missing_owner_only = [rule for rule in OWNER_ONLY_DENY_RULES if rule not in denied]
        if missing_owner_only:
            raise SystemExit(
                f"{relative_path}: missing deny rule(s) {missing_owner_only} for the owner-run "
                "scripts and the Vercel CLI"
            )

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
    schemas: dict[str, Draft202012Validator] = {}
    for schema_path in schema_paths:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        schemas[schema_path.name] = Draft202012Validator(schema)

    # The shipped payloads must fit their schemas, not only exist; hash agreement, evidence
    # offsets and file bytes are the ingestion tests' job.
    for relative_path, schema_name in PAYLOAD_PATHS:
        payload = json.loads((root / relative_path).read_text(encoding="utf-8"))
        errors = sorted(schemas[schema_name].iter_errors(payload), key=lambda e: e.json_path)
        if errors:
            raise SystemExit(
                f"{relative_path}: {errors[0].json_path}: {errors[0].message} "
                f"({len(errors)} error(s) against {schema_name})"
            )

    print(
        f"Validated {len(TOML_PATHS)} TOML file(s), {len(JSON_PATHS)} JSON settings file(s), "
        f"dependency declarations, {len(schema_paths)} JSON schema(s), and "
        f"{len(PAYLOAD_PATHS)} payload(s)."
    )


if __name__ == "__main__":
    main()
