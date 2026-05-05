"""
CI entry point — validates every prompt YAML in the repo.

Run locally:
    python scripts/validate_prompts.py

Run in CI (GitHub Actions, etc.):
    Same command. Exit code 0 = all valid, 1 = errors found.
"""

import sys
from pathlib import Path

# Make sibling package importable when running this script directly.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from promptops_core.validator import validate_all  # noqa: E402

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def main() -> int:
    errors = validate_all(PROMPTS_DIR)
    if errors:
        print("Prompt validation failed:\n", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        print(f"\n{len(errors)} error(s)", file=sys.stderr)
        return 1

    file_count = sum(1 for _ in PROMPTS_DIR.rglob("*.yaml"))
    print(f"All {file_count} prompt(s) valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
