"""
Build deployable artifacts from the source tree:

    dist/promptops_layer.zip   -> Lambda Layer (python/promptops_core/, python/prompts/, python/yaml/)
    dist/promptops_glue.zip    -> Glue --extra-py-files zip (promptops_core/, prompts/, yaml/)

Both ZIPs contain the same source code (promptops_core + prompts) but
laid out differently per runtime convention. Same code, two packagings —
that's the pattern.

Run:
    python scripts/build_artifacts.py
"""

import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = REPO_ROOT / "build"
DIST_DIR = REPO_ROOT / "dist"


def ensure_clean(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)


def install_runtime_deps_to(target: Path) -> None:
    """pyyaml is the only runtime dep; install into target with pip --target."""
    subprocess.check_call(
        [
            sys.executable, "-m", "pip", "install",
            "--target", str(target),
            "--quiet",
            "pyyaml>=6.0",
        ]
    )


def copy_source_to(target: Path) -> None:
    """Copy promptops_core/ + prompts/ into the target directory.

    Excludes __pycache__/ everywhere and *.yml from promptops_core/
    (so the deployment serverless.yml doesn't end up in the runtime artifact).
    """
    shutil.copytree(
        REPO_ROOT / "promptops_core",
        target / "promptops_core",
        ignore=shutil.ignore_patterns("__pycache__", "*.yml", "*.yaml"),
    )
    shutil.copytree(
        REPO_ROOT / "prompts",
        target / "prompts",
        ignore=shutil.ignore_patterns("__pycache__"),
    )


def build_lambda_layer() -> Path:
    """
    Lambda Layer convention: python/<your code>/.
    When uploaded as a Layer, Lambda extracts to /opt/, so the runtime
    sees /opt/python/promptops_core/ and /opt/python/prompts/.
    """
    layer_root = BUILD_DIR / "lambda_layer"
    python_dir = layer_root / "python"
    ensure_clean(layer_root)
    python_dir.mkdir()

    install_runtime_deps_to(python_dir)
    copy_source_to(python_dir)

    output = DIST_DIR / "promptops_layer"
    archive = shutil.make_archive(str(output), "zip", layer_root)
    return Path(archive)


def build_glue_zip() -> Path:
    """
    Glue --extra-py-files convention: flat ZIP with packages at the root.
    Spark adds the extracted directory to PYTHONPATH, so:
        from promptops_core.registry import load_prompt
    works identically to Lambda.
    """
    glue_root = BUILD_DIR / "glue_zip"
    ensure_clean(glue_root)

    install_runtime_deps_to(glue_root)
    copy_source_to(glue_root)

    output = DIST_DIR / "promptops_glue"
    archive = shutil.make_archive(str(output), "zip", glue_root)
    return Path(archive)


def main() -> None:
    DIST_DIR.mkdir(exist_ok=True)

    print("Building Lambda Layer...")
    layer_zip = build_lambda_layer()
    print(f"  -> {layer_zip.relative_to(REPO_ROOT)} ({layer_zip.stat().st_size // 1024} KB)")

    print("Building Glue --extra-py-files zip...")
    glue_zip = build_glue_zip()
    print(f"  -> {glue_zip.relative_to(REPO_ROOT)} ({glue_zip.stat().st_size // 1024} KB)")

    print("\nDone.")
    print("Next: upload artifacts to S3 and reference them in your serverless.yml")
    print("(Lambda Layer + Glue Job DefaultArguments). Phase 3 will wire that up.")


if __name__ == "__main__":
    main()
