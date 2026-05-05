"""
Prompt registry — single source of truth for loading prompts.

Reads YAML files from the repo's `prompts/` directory. Returns immutable
Prompt objects. Same import path works in every runtime (Lambda, Glue,
local scripts, agents) — the runtime doesn't know or care where the
prompts physically live, only that the registry returns one.

Usage:
    from promptops_core.registry import load_prompt

    p = load_prompt("customer-support.intent-classifier")
    rendered = p.template.format(user_message=msg, context=ctx)
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


@dataclass(frozen=True)
class Prompt:
    """An immutable prompt loaded from the registry."""

    id: str
    version: int
    owner: str
    model: str
    template: str
    tags: tuple[str, ...] = ()
    parent: int | None = None
    metrics: dict[str, Any] = field(default_factory=dict)


def _id_to_path(prompt_id: str) -> Path:
    """Convert a dotted prompt id to its YAML path on disk.

    Example: "customer-support.intent-classifier"
        -> prompts/customer_support/intent_classifier.yaml
    """
    parts = prompt_id.replace("-", "_").split(".")
    return PROMPTS_DIR.joinpath(*parts).with_suffix(".yaml")


def load_prompt(prompt_id: str) -> Prompt:
    """Load a prompt by id. Raises FileNotFoundError if not registered."""
    path = _id_to_path(prompt_id)
    if not path.exists():
        raise FileNotFoundError(
            f"Prompt '{prompt_id}' not found at {path.relative_to(PROMPTS_DIR.parent)}"
        )

    data = yaml.safe_load(path.read_text())
    return Prompt(
        id=data["id"],
        version=data["version"],
        owner=data["owner"],
        model=data["model"],
        template=data["template"],
        tags=tuple(data.get("tags", [])),
        parent=data.get("parent"),
        metrics=dict(data.get("metrics", {})),
    )
