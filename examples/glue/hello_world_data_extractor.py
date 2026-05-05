"""
Demo Glue job showing how to consume the SAME promptops_core registry
that Lambda functions use — packaged as `--extra-py-files` instead of
a Lambda Layer, but consumed identically.

The punchline: the import statement is the same as the Lambda's.

    from promptops_core.registry import load_prompt

The job code does not know whether it runs in Lambda or Glue. The
packaging mechanic is invisible at the import boundary.

Build the Glue ZIP with `scripts/build_artifacts.py`, upload to S3,
then reference it in your Glue job's DefaultArguments:

    --extra-py-files: s3://<bucket>/glue-libraries/promptops_glue_<stage>.zip
    --service-name:   hello-world
"""

import sys

from awsglue.utils import getResolvedOptions  # type: ignore[import-not-found]

from promptops_core.observability import (
    EVENT_COMPLETED,
    EVENT_INVOKED,
    log_prompt_event,
)
from promptops_core.registry import load_prompt

PROMPT_ID = "customer-support.intent-classifier"


def main() -> None:
    args = getResolvedOptions(sys.argv, ["JOB_NAME"])
    prompt = load_prompt(PROMPT_ID)

    log_prompt_event(
        EVENT_INVOKED,
        prompt,
        job_name=args["JOB_NAME"],
        runtime="glue",
    )

    # In a real job you'd:
    #   1. Read input data from S3 / Glue catalog (Spark DataFrame)
    #   2. For each row, render prompt.template with the row's context
    #   3. Call the model (Bedrock with prompt.model) — typically via
    #      a UDF or a batched async call
    #   4. Write classified results back to S3 / target table
    #   5. Emit one log_prompt_event(EVENT_COMPLETED, ...) per call so
    #      observability can attribute cost / latency / accuracy to this
    #      prompt id+version
    records_processed = 0  # Stub

    log_prompt_event(
        EVENT_COMPLETED,
        prompt,
        job_name=args["JOB_NAME"],
        runtime="glue",
        records_processed=records_processed,
    )


if __name__ == "__main__":
    main()
