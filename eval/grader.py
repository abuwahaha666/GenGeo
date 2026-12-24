"""Rubric grader: binary, atomic verifiers weighted by difficulty.

Verifier types
  numeric    exact-value check on result.key_values[key] (falls back to numbers in the answer text)
  cites      doc_id must appear in citations
  not_cites  doc_id must NOT appear in citations
  llm        binary LLM-as-judge on free-text criteria
  tool_result  executed call with expected arguments and JSON output
  tool_input   value from a prior SQL result used in a successful call
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from gengeo.agent import AgentResult, parse_json_reply
from gengeo.llm import ChatModel

WEIGHTS = {"low": 1, "medium": 2, "high": 3}
NUM_RE = re.compile(r"-?\d[\d,]*\.?\d*")

JUDGE_PROMPT = """You are grading an engineering answer against ONE criterion.
Judge only whether the criterion is met. Be strict: partial or vague = not met.

Criterion: {criteria}

Answer under evaluation:
{answer}

Reply with JSON only: {{"met": true|false, "reason": "<one sentence>"}}"""


@dataclass
class VerifierResult:
    id: str
    met: bool
    difficulty: str
    detail: str


def _close(value, target: float, rel_tol: float) -> bool:
    try:
        v = float(str(value).replace(",", ""))
    except ValueError:
        return False
    return abs(v - target) <= max(rel_tol * abs(target), 1e-9)


def check_numeric(v: dict, result: AgentResult) -> tuple[bool, str]:
    if v["key"] in result.key_values:
        got = result.key_values[v["key"]]
        return _close(got, v["target"], v["rel_tol"]), f"key_values[{v['key']}]={got}"
    nums = NUM_RE.findall(result.answer)
    hit = any(_close(n, v["target"], v["rel_tol"]) for n in nums)
    return hit, f"key missing; searched answer text ({'found' if hit else 'not found'})"


def check_tool(v: dict, result: AgentResult) -> tuple[bool, str]:
    """Match executed arguments and output, optionally requiring a prior lab lookup."""
    lookup = v.get("lookup")
    for index, step in enumerate(result.steps):
        if step.action != v["action"] or not isinstance(step.args, dict):
            continue
        if any(step.args.get(key) != value or (isinstance(value, bool) and step.args[key] is not value)
               for key, value in v["args"].items()):
            continue
        try:
            output = json.loads(step.observation or "")
        except (ValueError, TypeError):
            continue
        if not isinstance(output, dict):
            continue
        if any(output.get(key) != value for key, value in v["output"].items()):
            continue
        if lookup is None:
            return True, f"Tool arguments and output matched at step {index + 1}"
        for prior_index, prior in enumerate(result.steps[:index], 1):
            if prior.action != "sql_query" or not prior.observation:
                continue
            header, *rows = prior.observation.splitlines()
            columns = [cell.strip().lower() for cell in header.split("|")]
            if not {"sample_id", lookup["column"]}.issubset(columns):
                continue
            for row in rows:
                values = [cell.strip() for cell in row.split("|")]
                if len(values) != len(columns):
                    continue
                record = dict(zip(columns, values))
                if (record["sample_id"] == lookup["sample_id"]
                        and _close(record[lookup["column"]], step.args[lookup["argument"]], 0)):
                    return True, f"SQL row at step {prior_index} matches calculator input at step {index + 1}"
    return False, "No matching executed call with the required arguments, output, and source evidence"


def check_llm(v: dict, result: AgentResult, judge: ChatModel) -> tuple[bool, str]:
    reply = judge.chat([{"role": "user", "content": JUDGE_PROMPT.format(criteria=v["criteria"], answer=result.answer)}])
    try:
        out = parse_json_reply(reply)
        return bool(out["met"]), out.get("reason", "")
    except Exception as e:  # judge format failure counts as not met, and is visible in the report
        return False, f"judge parse error: {e}"


def grade(task: dict, result: AgentResult, judge: ChatModel | None) -> dict:
    results: list[VerifierResult] = []
    cites = {c.strip() for c in result.citations}
    cited_docs = cites.copy()
    for citation in cites:
        doc_id, _, chunk = citation.rpartition("#")
        if chunk.isdecimal():
            cited_docs.add(doc_id)
    for v in task["verifiers"]:
        t = v["type"]
        if t == "numeric":
            met, detail = check_numeric(v, result)
        elif t == "cites":
            met, detail = v["doc_id"] in cited_docs, f"citations={sorted(cites)}"
        elif t == "not_cites":
            met, detail = v["doc_id"] not in cited_docs, f"citations={sorted(cites)}"
        elif t in {"tool_result", "tool_input"}:
            met, detail = check_tool(v, result)
        elif t == "llm":
            if judge is None:
                met, detail = False, "skipped (no judge)"
            else:
                met, detail = check_llm(v, result, judge)
        else:
            raise ValueError(f"unknown verifier type {t}")
        results.append(VerifierResult(v["id"], met, v["difficulty"], detail))

    total = sum(WEIGHTS[r.difficulty] for r in results)
    earned = sum(WEIGHTS[r.difficulty] for r in results if r.met)
    return {"task_id": task["id"], "score": round(earned / total, 3),
            "verifiers": [r.__dict__ for r in results]}
