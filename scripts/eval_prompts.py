"""
Behavioral evaluation — runs each prompt against test cases and compares
accuracy to the baseline declared in the prompt's metadata.

Run:
    python scripts/eval_prompts.py
    python scripts/eval_prompts.py --verbose

CI runs this on every PR. A drop below `baseline_accuracy` fails the build.

The model call is stubbed with a keyword classifier so the demo runs
without API keys. In real usage, replace `classify_stub()` with your
model client (Bedrock, Anthropic, OpenAI).
"""

import argparse
import sys
from pathlib import Path

import yaml

# Make sibling package importable when running this script directly.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from promptops_core.registry import load_prompt  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = REPO_ROOT / "tests" / "eval"


# --- Stub model -----------------------------------------------------------
# Real implementation: replace with your model client.
INTENT_KEYWORDS: dict[str, list[str]] = {
    "billing": ["charge", "invoice", "bill", "refund", "payment", "price", "money"],
    "technical": ["crash", "error", "bug", "broken", "not working", "isn't working", "fail", "issue"],
    "sales": ["pricing", "upgrade", "team", "trial", "offer"],
    "retention": ["cancel", "unsubscribe", "downgrade", "leave", "switch"],
}

# When multiple intents tie, retention wins — matches real-world routing
# where "I want to cancel" trumps every other reason in the message.
INTENT_PRIORITY = ["retention", "technical", "billing", "sales"]


def classify_stub(prompt_template: str, user_message: str) -> str:
    """Stub model — keyword matching with priority tie-breaking."""
    msg = user_message.lower()
    scores: dict[str, int] = {
        intent: sum(1 for kw in keywords if kw in msg)
        for intent, keywords in INTENT_KEYWORDS.items()
    }
    max_score = max(scores.values())
    if max_score == 0:
        return "other"
    for intent in INTENT_PRIORITY:
        if scores.get(intent, 0) == max_score:
            return intent
    return "other"


# --- Eval runner ----------------------------------------------------------

def evaluate_prompt(prompt_id: str, eval_path: Path, verbose: bool = False) -> tuple[float, int, int]:
    """Run all test cases for a prompt. Returns (accuracy, passes, total)."""
    cases = yaml.safe_load(eval_path.read_text())["cases"]
    prompt = load_prompt(prompt_id)

    passes = 0
    for case in cases:
        prediction = classify_stub(prompt.template, case["input"])
        is_correct = prediction == case["expected"]
        passes += int(is_correct)
        if verbose:
            mark = "PASS" if is_correct else "FAIL"
            print(
                f"  [{mark}] expected={case['expected']:10} "
                f"got={prediction:10} input={case['input']!r}"
            )

    accuracy = passes / len(cases) if cases else 1.0
    return accuracy, passes, len(cases)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()

    failures = 0
    eval_files = sorted(EVAL_DIR.rglob("*.yaml"))

    if not eval_files:
        print("No eval files found in tests/eval/")
        return 0

    for eval_file in eval_files:
        try:
            data = yaml.safe_load(eval_file.read_text())
            prompt_id = data["prompt_id"]
            prompt = load_prompt(prompt_id)
        except Exception as exc:
            print(f"ERROR  {eval_file.relative_to(REPO_ROOT)}: {exc}")
            failures += 1
            continue

        baseline = prompt.metrics.get("baseline_accuracy")
        accuracy, passes, total = evaluate_prompt(prompt_id, eval_file, args.verbose)

        status = "PASS"
        baseline_repr = f"{baseline}" if baseline is not None else "n/a"
        if baseline is not None and accuracy < baseline:
            status = "FAIL"
            failures += 1

        print(
            f"{status}  {prompt_id}  v{prompt.version}  "
            f"accuracy={accuracy:.2f} ({passes}/{total})  baseline={baseline_repr}"
        )

    if failures > 0:
        print(f"\n{failures} prompt(s) failed evaluation", file=sys.stderr)
        return 1

    print("\nAll prompt evaluations passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
