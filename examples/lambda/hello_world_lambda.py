"""
Demo Lambda showing how to consume the shared promptops_core registry
deployed via Lambda Layer.

The Lambda Layer is built by `scripts/build_artifacts.py` and contains:
    /opt/python/promptops_core/    -> the loader + observability package
    /opt/python/prompts/           -> the YAML prompt files
    /opt/python/yaml/              -> pyyaml runtime dep

Same import path works in Glue — see examples/glue/hello_world_data_extractor.py.
That's the "one source, two packagings" pattern.
"""

import json
import time

from promptops_core.observability import (
    EVENT_COMPLETED,
    EVENT_FAILED,
    EVENT_INVOKED,
    log_prompt_event,
)
from promptops_core.registry import load_prompt

PROMPT_ID = "customer-support.intent-classifier"


def handler(event, context):
    user_message = event.get("message", "")
    prompt = load_prompt(PROMPT_ID)
    request_id = getattr(context, "aws_request_id", "local")

    log_prompt_event(
        EVENT_INVOKED,
        prompt,
        request_id=request_id,
        user_message_length=len(user_message),
    )

    start = time.perf_counter()
    try:
        # Real implementation: call the model here. For example:
        #     import boto3
        #     client = boto3.client("bedrock-runtime")
        #     response = client.invoke_model(
        #         modelId=prompt.model,
        #         body=json.dumps({
        #             "system": prompt.template,
        #             "messages": [{"role": "user", "content": user_message}],
        #         }),
        #     )
        # The return shape below is stubbed so the demo runs without API keys.
        intent = "billing"
        latency_ms = int((time.perf_counter() - start) * 1000)
    except Exception as exc:
        log_prompt_event(EVENT_FAILED, prompt, request_id=request_id, error=str(exc))
        raise

    log_prompt_event(
        EVENT_COMPLETED,
        prompt,
        request_id=request_id,
        latency_ms=latency_ms,
        intent=intent,
    )

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(
            {
                "prompt_id": prompt.id,
                "prompt_version": prompt.version,
                "model": prompt.model,
                "intent": intent,
            }
        ),
    }
