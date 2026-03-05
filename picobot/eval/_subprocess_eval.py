"""Subprocess entry point for running eval with modified source code.

Invoked by EvalImproveLoop when re-evaluating worktree changes that include
source code modifications. Runs in a subprocess with PYTHONPATH set to the
worktree so that modified picobot source code takes effect.

Usage:
    python -m picobot.eval._subprocess_eval \
        --output /path/to/results.json \
        [--level N] [--task TASK_ID] [--runs K] \
        [--workspace-overlay /path/to/overlay]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run eval in subprocess")
    parser.add_argument("--output", required=True, help="Output JSON file path")
    parser.add_argument("--level", type=int, default=None, help="Filter by level")
    parser.add_argument("--task", default=None, help="Single task ID")
    parser.add_argument("--runs", type=int, default=1, help="Runs per task")
    parser.add_argument("--workspace-overlay", default=None, help="Workspace overlay dir")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")

    try:
        from picobot.config.loader import load_config
        from picobot.eval.graders import configure_llm_judge
        from picobot.eval.runner import EvalRunner
        from picobot.providers.litellm_provider import LiteLLMProvider

        config = load_config()
        api_key = config.get_api_key()
        if not api_key:
            print("ERROR: No API key configured", file=sys.stderr)
            sys.exit(1)

        provider = LiteLLMProvider(
            api_key=api_key,
            default_model=config.agents.defaults.model,
            api_base=config.get_api_base(),
        )
        configure_llm_judge(provider)

        overlay = Path(args.workspace_overlay) if args.workspace_overlay else None
        runner = EvalRunner(
            provider=provider,
            config=config,
            workspace_overlay=overlay,
        )

        suite = asyncio.run(runner.run(
            level=args.level,
            task_id=args.task,
            runs=args.runs,
        ))

        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(suite.model_dump_json(indent=2))

    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        # Write a minimal error result so the caller can detect failure
        error_result = {"error": str(exc)}
        Path(args.output).write_text(json.dumps(error_result))
        sys.exit(1)


if __name__ == "__main__":
    main()
