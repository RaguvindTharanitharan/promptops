"""
Prompt validator — runs on every PR via scripts/validate_prompts.py.

The validator checks each YAML prompt for:
1. Required fields are present
2. Field types are correct
3. Template body is non-empty
4. ID matches the file path (catches accidental moves/renames)

Add behavioral evaluation (model calls, metric comparisons) in a
follow-up phase — keep this module focused on static schema checks
that run cheaply on every commit.
"""

from pathlib import Path
from typing import Any

import yaml

REQUIRED_FIELDS: dict[str, type] = {
    "id": str,
    "version": int,
    "owner": str,
    "model": str,
    "template": str,
    "tags": list,
}


def _expected_id_from_path(path: Path, prompts_root: Path) -> str:
    """Derive the expected prompt id from its path on disk.

    prompts/customer_support/intent_classifier.yaml
        -> "customer-support.intent-classifier"
    """
    relative = path.relative_to(prompts_root).with_suffix("")
    return ".".join(part.replace("_", "-") for part in relative.parts)


def validate_file(path: Path, prompts_root: Path) -> list[str]:
    """Validate a single prompt YAML. Returns list of error messages."""
    errors: list[str] = []

    try:
        data: Any = yaml.safe_load(path.read_text())
    except yaml.YAMLError as exc:
        return [f"{path}: invalid YAML — {exc}"]

    if not isinstance(data, dict):
        return [f"{path}: top-level must be a mapping"]

    for field_name, expected_type in REQUIRED_FIELDS.items():
        if field_name not in data:
            errors.append(f"{path}: missing required field '{field_name}'")
            continue
        if not isinstance(data[field_name], expected_type):
            errors.append(
                f"{path}: field '{field_name}' must be {expected_type.__name__}, "
                f"got {type(data[field_name]).__name__}"
            )

    if isinstance(data.get("template"), str) and not data["template"].strip():
        errors.append(f"{path}: template is empty")

    expected_id = _expected_id_from_path(path, prompts_root)
    actual_id = data.get("id")
    if isinstance(actual_id, str) and actual_id != expected_id:
        errors.append(
            f"{path}: id '{actual_id}' does not match expected '{expected_id}' "
            f"derived from file path. Either rename the file or update the id."
        )

    if "version" in data and isinstance(data["version"], int) and data["version"] < 1:
        errors.append(f"{path}: version must be >= 1")

    return errors


def validate_all(prompts_root: Path) -> list[str]:
    """Validate every prompt under prompts_root. Returns all errors."""
    all_errors: list[str] = []
    for path in sorted(prompts_root.rglob("*.yaml")):
        all_errors.extend(validate_file(path, prompts_root))
    return all_errors
