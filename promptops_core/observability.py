"""
Structured event helpers for prompt invocations.

Every prompt call should emit at least one structured event so downstream
observability can:
- Trace any model output back to the prompt id + version that produced it
- Detect drift in cost, latency, or quality over time
- Filter logs by prompt owner, model, or stage

The event schema is deliberately minimal — extend via **extra kwargs.
"""

import json
import sys
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from promptops_core.registry import Prompt

# Event type constants — use these for consistency across runtimes.
EVENT_INVOKED = "prompt_invoked"
EVENT_COMPLETED = "prompt_completed"
EVENT_FAILED = "prompt_failed"


def log_prompt_event(event_type: str, prompt: "Prompt", **extra: Any) -> None:
    """Emit a structured JSON event for a prompt invocation.

    The event is written as a single line of JSON to stdout, which:
    - In Lambda, lands in CloudWatch Logs as a structured event
    - In Glue (continuous logging enabled), lands in CloudWatch Logs
    - Locally, can be piped to any log sink your observability stack uses

    Required fields (always present):
        event           — event type (use EVENT_* constants)
        prompt_id       — prompt identifier
        prompt_version  — version pinned at deploy time
        prompt_owner    — team accountable
        prompt_model    — target model id

    Pass anything else via **extra: latency_ms, tokens, error, request_id, etc.
    """
    payload: dict[str, Any] = {
        "event": event_type,
        "prompt_id": prompt.id,
        "prompt_version": prompt.version,
        "prompt_owner": prompt.owner,
        "prompt_model": prompt.model,
    }
    payload.update(extra)
    print(json.dumps(payload), file=sys.stdout)
