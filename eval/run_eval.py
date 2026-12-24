"""Run agent vs naive RAG on the task set and write a report.

python -m eval.run_eval --modes agent naive --out eval/results
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

import httpx

from gengeo.agent import Agent, NaiveRAG
from gengeo.config import settings
from gengeo.llm import ModelConfigurationError, OpenAICompatibleChat
from gengeo.tools import build_tools
from gengeo.tools.retrieval import HybridRetriever

from .grader import grade

TASKS = Path(__file__).parent / "tasks.jsonl"


def load_tasks(path: Path = TASKS) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modes", nargs="+", choices=("agent", "naive"), default=["agent", "naive"])
    ap.add_argument("--out", default="eval/results")
    ap.add_argument("--no-judge", action="store_true")
    args = ap.parse_args()

    try:
        llm = OpenAICompatibleChat()
        judge = None if args.no_judge else OpenAICompatibleChat(model=settings.judge_model)
    except ModelConfigurationError as exc:
        ap.error(str(exc))

    out = Path(args.out)
    outputs = ["report.md", "error.txt", *(f"{mode}.jsonl" for mode in args.modes)]
    if any((out / name).exists() for name in outputs):
        ap.error(f"Output directory already contains evaluation results: {out}. Choose a fresh --out directory.")
    out.mkdir(parents=True, exist_ok=True)
    retriever = HybridRetriever()
    tools = build_tools(retriever)

    tasks = load_tasks()
    summary = {}
    for mode in args.modes:
        runner = Agent(llm, tools) if mode == "agent" else NaiveRAG(llm, retriever)
        scores = {}
        summary[mode] = scores
        with (out / f"{mode}.jsonl").open("w", encoding="utf-8") as trace:
            for task in tasks:
                t0 = time.time()
                try:
                    phase = "solving"
                    res = runner.run(task["prompt"])
                    phase = "grading"
                    g = grade(task, res, judge)
                except httpx.HTTPError as exc:
                    detail = str(exc).splitlines()[0]
                    if isinstance(exc, httpx.HTTPStatusError):
                        try:
                            message = exc.response.json()["error"]["message"]
                        except (ValueError, KeyError, TypeError):
                            message = ""
                        if isinstance(message, str) and message:
                            authorization = exc.request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
                            if authorization:
                                message = message.replace(authorization, "[redacted]")
                            detail += " — " + " ".join(message.split())[:500]
                        request_id = exc.response.headers.get("x-request-id")
                        if request_id:
                            detail += f" (request ID {request_id})"
                    failure = f"[{mode}] {task['id']} ({phase}): {detail}"
                    print(failure, file=sys.stderr)
                    (out / "error.txt").write_text(failure + "\n", encoding="utf-8")
                    print(f"Completed cases are saved in {out}.", file=sys.stderr)
                    raise SystemExit(1) from None

                g.update(mode=mode, latency_s=round(time.time() - t0, 1), steps=len(res.steps), result=asdict(res))
                trace.write(json.dumps(g) + "\n")
                trace.flush()
                scores[task["id"]] = g["score"]
                print(f"[{mode}] {task['id']}: score={g['score']} steps={g['steps']}", flush=True)

    lines = ["| task | " + " | ".join(summary) + " |", "|---|" + "---|" * len(summary)]
    for task in tasks:
        lines.append(f"| {task['id']} | " + " | ".join(f"{scores[task['id']]:.2f}" for scores in summary.values()) + " |")
    lines.append("| **mean** | " + " | ".join(
        f"**{sum(scores.values()) / len(scores):.2f}**" for scores in summary.values()) + " |")
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
