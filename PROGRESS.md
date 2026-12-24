# GenGeo sprint progress

Updated: November 21, 2026, America/Chicago.
Deadline: December 20, 2026.
Project: /home/xiluo/AI/Gengeo in Ubuntu WSL.

## Current status

Existing GenGeo foundation inspected. CSV MVP planned; no CSV implementation or
runtime verification performed in this change. Created AGENTS.md, PLAN.md and
PROGRESS.md in this project, rather than the earlier RAG workspace.

## Verified inspection evidence

Used directory listing and rg --files, excluding environment/cache directories.
Read README.md, pyproject.toml, gengeo/agent.py, tools/__init__.py,
tools/geocalc.py, config.py, api.py, tests/test_gengeo.py, eval/tasks.jsonl,
eval/run_eval.py and eval/grader.py. No AGENTS.md was found in the checked
ancestor paths or recursive project inventory before this change.

Observed in source:

- Existing framework-free single Agent, JSON-action parsing, step budget,
  recovery from malformed JSON and in-memory Step trace; NaiveRAG is a baseline.
- Four registered tools: search_docs, read_document, sql_query and calculate.
- Deterministic stress, settlement and consolidation-time calculators.
- Existing FastAPI entry point and configurable OpenAI-compatible model client.
- Python >=3.10; declared FastAPI, Uvicorn, Pydantic and httpx dependencies;
  pytest is a development dependency. Matplotlib is not declared.
- Nine test functions cover calculators, retrieval, SQL, scripted agent behavior
  and grading. Five benchmark tasks are defined (T1 through T5).
- Corpus files and data/hpg2041.sqlite exist; database contents were not queried.
- No CSV inspection/statistics/plotting workflow or CSV/PNG export path appeared
  in the inspected implementation. Existing evaluation code writes JSONL and
  Markdown; this is not the requested CSV artifact pipeline.
- Existing README includes broader roadmap ideas, including multiple agents;
  AGENTS.md and PLAN.md constrain this sprint to the requested single agent.

These findings establish source structure, not passing tests, correct engineering
results or a completed end-to-end agent run. No existing application code,
database, credentials or dependency files were changed.

## Implementation and evaluation status

| Item | Status | Evidence |
| --- | --- | --- |
| Existing single-agent/tool foundation | Present, not executed here | gengeo/agent.py and tools/__init__.py |
| Existing calculators and tests | Present, not verified here | tools/geocalc.py and tests/test_gengeo.py |
| Existing benchmark definitions | 5 present; 0 executed here | eval/tasks.jsonl |
| CSV inspection/statistics/plotting | Planned, not implemented | PLAN.md tool contracts |
| CSV/PNG/Markdown task outputs | Not generated | No CSV workflow run |
| Durable CSV execution/error logging | Specified only | Existing trace is in memory |
| CSV benchmark suite | 15 planned; 0 executed | PLAN.md C01-C15 |
| Scope, architecture and learning rules | Documented | AGENTS.md and PLAN.md |

No application tests, model calls or benchmark runs were made in this planning
step. Expected mean 20 C and sample std 2 C are hand-derived fixture oracles,
not observed software results. No MVP completion or benchmark score is claimed.

## Next steps

1. Establish the existing offline test baseline with python -m pytest -q in the
   project environment. Record exact command, versions and observed outcome.
2. Implement the three deterministic CSV functions and thin csv_workflow CLI
   using the planned three-row fixture. Add Matplotlib only at that stage.
3. Run the command in PLAN.md; verify count 3, mean 20, sample std 2, min 18,
   max 22 and one exceedance. Inspect PNG/report and record artifact paths.
4. Verify invalid-input and output/plot-failure handling plus durable logs.
5. Expose the functions through the existing single Agent without requiring
   retrieval/SQL setup for the CSV task. Verify actual three-tool execution.
6. Create and execute all 15 CSV benchmark tasks, preserve existing five tasks,
   record results honestly and deliver by December 20.

## Deferred work

No model/provider changes, frontend, additional agents, retriever upgrades,
cloud deployment or general engineering-analysis expansion in this first slice.

## December 13 live evaluation

Offline command:
```sh
/tmp/gengeo-eval-env/bin/python -B -m pytest -q -p no:cacheprovider
```
Observed: 9 passed in 0.06s. These offline tests include scripted agent behavior.

Live command, run from the repository root in Ubuntu:
```sh
env GENGEO_LLM_BASE_URL=http://127.0.0.1:11434/v1 GENGEO_LLM_MODEL=hf.co/bartowski/Llama-3.2-1B-Instruct-GGUF:Q4_K_M GENGEO_JUDGE_MODEL=hf.co/bartowski/Llama-3.2-1B-Instruct-GGUF:Q4_K_M /tmp/gengeo-eval-env/bin/python -u -B -m eval.run_eval --modes agent naive --out eval/results/llama-1b-2026-12-13
```
Observed: all five existing tasks ran in both modes. Mean weighted rubric
scores were 0.03 for Agent and 0.13 for naive RAG. The groundwater
case accounted for the score gap. The agent ended after one iteration with
zero tool calls on every task. The installed Llama 3.2 1B model served as both
answer model and automated judge. The agent time-to-90% case had one judge
response parse error. See [report and per-case results](eval/results/llama-1b-2026-12-13/report.md).

## December 14 multi-document upgrade

The existing agent can inventory, search, and read a configured folder with
text-bearing PDF, XLSX, CSV, Markdown, and plain-text sources. The API accepts
an optional per-request step budget from 1 to 120. See the README for setup
and source format limits.

```sh
/tmp/gengeo-upgrade-env/bin/python -B -m pytest -q -p no:cacheprovider
```

Observed: 11 passed in 0.52 seconds, with one Starlette TestClient deprecation
warning. Synthetic files verified citations for PDF pages, Excel sheet rows,
CSV records, and text lines. An API test with scripted model replies verified
31 tool calls and a final answer on turn 32 under a 40-turn budget. Live-model
engineering synthesis accuracy remains unmeasured for this workflow.

## Hosted model configuration

GenGeo requires an explicit model endpoint and no longer defaults to Ollama.
Both the API and evaluation runner use the shared configuration. The OpenAI
example uses GPT-5.4 mini and reads the API key from the environment.

```sh
/tmp/gengeo-hosted-tests/bin/python -B -m pytest -q -p no:cacheprovider
```

Observed: 12 passed in 0.51 seconds with the existing Starlette TestClient
deprecation warning. The new offline test mocks the HTTP response and verifies
endpoint opt-in, missing credentials, request settings, and credential scope.
No hosted request was made.

## Local environment file

The API and benchmark read the repository-root .env using python-dotenv.
Existing process environment values take precedence. The tracked template
contains the hosted URL, model, and an empty key field.

```sh
/tmp/gengeo-dotenv-tests/bin/python -B -m pytest -q -p no:cacheprovider
```

Observed: 12 passed in 0.49 seconds with one Starlette TestClient deprecation
warning. A separate configuration import confirmed the URL and model loaded.
No hosted request was made.

## T2 trace-based evaluation

T2 v2 checks the executed consolidation calculator arguments and drainage
path output. T2 v3 links the governing sample and coefficient in an earlier
SQL result to the calculator input. T2 v1 still checks the reported time.
These checks use recorded actions and observations.

```sh
/tmp/gengeo-dotenv-tests/bin/python -B -m pytest -q -p no:cacheprovider
```

Observed: 13 passed in 0.57 seconds with one Starlette deprecation warning.
Offline rescoring with grade(task, AgentResult(...), None) on the saved
20261214-222645 T2 results gave Agent 1.00 and naive RAG 0.00. The previous
Agent score was 0.50 under the original answer-text rubric. This was a
rubric change applied to a saved run, with no new model execution.

## T2 lab sample provenance

The agent prompt asks for sample_id in consolidation test query results and
for a lookup by that ID when the current source names the governing sample.

```sh
/tmp/gengeo-provenance/bin/python -B -m pytest -q -p no:cacheprovider
```

Observed 13 passed with one Starlette warning. An offline check executed the
SQL lookup for B2-ST4 and the consolidation calculator, then graded those
observations and a supplied final result. T2 scored 1.00 and v3 passed.
Live model compliance with the revised prompt remains unverified.

## T1 stress depth instructions

The stress calculator tool description now gives the common-datum depth
rule and examples for mats at grade and below grade.

```sh
/tmp/gengeo-provenance/bin/python -B -m pytest -q -p no:cacheprovider
```

Observed 13 passed in 0.55 seconds with one Starlette warning.
Live model compliance with the revised tool description remains unverified.

## Benchmark HTTP failure handling

The runner writes each completed case immediately. A provider HTTP failure
records the failed mode, task, status, and available error message in
error.txt and exits with status 1. Finished score reports require all cases.

```sh
/tmp/gengeo-provenance/bin/python -B -m pytest -q -p no:cacheprovider
```

Observed 14 passed in 0.50 seconds with one Starlette warning. A mocked
HTTP 400 verified that the prior case survived, the credential was redacted,
and no complete report was generated. The original HTTP 400 response body
and partial case traces were unavailable.

## T2 recovery after an empty lab query

Run 20261223-224352 retrieved a partial Rev B excerpt and queried the boring
column using the project name. The SQL tool returned zero rows, and the
agent stopped without a calculation. The prompt now directs the agent to
read the current report and verify lookup IDs before declaring missing data.

```sh
/tmp/gengeo-provenance/bin/python -B -m pytest -q -p no:cacheprovider
```

Observed 14 passed in 0.50 seconds with one Starlette warning. Live model
compliance and any change in benchmark scores remain unverified.

## T1 settlement method grading

T1 v5 now verifies the executed settlement calculator branch and the
1650 psf preconsolidation pressure in the tool arguments. Offline verification
against saved run 20261223-224637 matched step 8.

```sh
/tmp/gengeo-provenance/bin/python -B -m pytest -q -p no:cacheprovider
```

Observed 14 passed in 0.50 seconds with one Starlette warning.

## Citation matching and T4 wording

The document checks now recognize numeric chunk citations. The T4 rubric
accepts abstention scoped to the supplied records. Saved run 20261223-230322
identified the T5 failure as an HTTP 400 during solving.

```sh
/tmp/gengeo-provenance/bin/python -B -m pytest -q -p no:cacheprovider
```

Observed 14 passed in 0.49 seconds with one Starlette warning. The T1 grader
fixture covers current and superseded report chunk citations. T4 has not
been regraded with a live judge.
