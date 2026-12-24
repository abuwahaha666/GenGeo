# GenGeo — Agentic RAG for Geotechnical Engineering

GenGeo is a tool-using agent that answers engineering questions from a consulting firm's
project files. It retrieves evidence, queries lab data, delegates every calculation to
deterministic geotechnical calculators, and cites what it used. A rubric-based evaluation
harness measures whether it beats single-shot RAG on multi-hop, trap-laden tasks.

> **Why this exists:** naive RAG retrieves the top chunk and answers. Real engineering files
> contain superseded revisions, hearsay, correlation-based placeholders and missing scope.
> A wrong-but-plausible number is worse than no answer. GenGeo is built and evaluated for that.

## Architecture

```
            ┌──────────────────────────── Agent loop (ReAct, JSON actions, step budget) ───┐
question ─▶ │  LLM  ──▶ action ──▶ tool ──▶ observation ──▶ LLM ... ──▶ final{answer,     │
            │                                                          key_values,citations}│
            └───────┬───────────────┬────────────────┬──────────────────┬────────────────────┘
                    │               │                │                  │
             search_docs     read_document       sql_query          calculate
          BM25 + dense + RRF   full doc by id   read-only SQLite   effective_stress
          (status/date in       (revision        boring logs +     stress_increase_2to1
           every hit)            checks)          oedometer data   consolidation_settlement
                                                                   time_to_consolidation
```

| Component | File | Notes |
|---|---|---|
| Hybrid retriever | `gengeo/tools/retrieval.py` | BM25 from scratch, optional embeddings via any OpenAI-compatible endpoint, reciprocal rank fusion. Each hit shows doc status and date. |
| SQL tool | `gengeo/tools/sql.py` | Read-only connection plus a single-SELECT guard. |
| Calculators | `gengeo/tools/geocalc.py` | NC/OC consolidation, 2:1 stress distribution, effective stress, Terzaghi time rate. |
| Agent | `gengeo/agent.py` | Framework-free ReAct loop with format-error recovery, a step budget and a full trace. Includes a `NaiveRAG` baseline. |
| API | `gengeo/api.py` | `POST /ask {"question", "mode": "agent"/"naive"}` |
| Eval | `eval/` | Tasks with golden answers and binary, atomic verifiers weighted by difficulty. |

## The project world (fictional)

`data/corpus/` holds a small, internally consistent project record for a fictional firm,
Halvorsen & Pike Geotechnical, on project HPG-2041 (a distribution-center mat foundation).
`data/seed_db.py` builds the matching boring-log and oedometer database.

Deliberate traps:

| Trap | Wrong path | Effect |
|---|---|---|
| Superseded report Rev A (GWT 15 ft, correlated Cc = 0.36) | Uses the top BM25 hit without checking status | 8.2 in instead of 10.7 in |
| Overconsolidated clay (σ'p = 1650 psf) | Normally consolidated formula | 11.6 in |
| Superseded Loads Memo No. 2 (1,350 psf) | Uses the memo mentioned in passing | 9.8 in |
| Drainage boundary (free-draining sand below) | Single drainage | 18.6 yr instead of 4.6 yr |
| Superintendent's hearsay ("clay is stiff") | Repeats it | Wrong conclusion |
| Pavement lime content (not in record) | Hallucinates a percentage | Should abstain |

## Evaluation

`eval/tasks.jsonl` holds each task with a golden answer and its verifiers:

- `numeric`: checks an exact value in `key_values` within a tolerance (falls back to the answer text)
- `cites` / `not_cites`: provenance checks, such as "must not rely on Rev A"
- `llm`: a binary LLM judge on one atomic criterion

Weights are low = 1, medium = 2, high = 3. The task score is the weighted fraction of verifiers met.

```bash
run_dir="eval/results/$(date +%Y%m%d-%H%M%S)"
python -m eval.run_eval --modes agent naive --out "$run_dir"
```

Report to fill in once runs exist:

| Model | Mode | Mean score | Avg steps | p50 latency |
|---|---|---|---|---|
| gpt-5.4-mini | naive | – | 1 | – |
| gpt-5.4-mini | agent | – | – | – |

## Quickstart

GenGeo loads the repository-root `.env` for both the API and benchmark.
Copy `.env.example` to `.env` if needed and fill in `OPENAI_API_KEY`. The template
sets the hosted OpenAI URL and model. Values already exported in your shell
take precedence, so clear any stale GenGeo settings before switching
providers. For another OpenAI-compatible provider, set its URL, model, and
`GENGEO_LLM_API_KEY`. Use only project materials you are authorized to send to
the selected provider, as requests can include retrieved document excerpts.

```bash
pip install -e ".[dev]"
python -m pytest -q
uvicorn gengeo.api:app --reload
curl -X POST localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question": "Estimate primary consolidation settlement under the Building A mat."}'
```

## Roadmap

- [ ] **Corpus scale-up:** add public-domain FHWA and USGS geotechnical documents and more fictional projects, then grow to 30–50 tasks.
- [ ] **Corrective loop:** let a self-check step re-retrieve when citations include a SUPERSEDED doc or a numeric claim lacks a calculator call.
- [ ] **Native tool-calling:** add an option for native tool calls and compare against the JSON protocol, measuring format-error rate.
- [ ] **Reranker:** add a cross-encoder after RRF and measure retrieval recall@k on gold evidence spans (reuse the GeoRAG metrics).
- [ ] **Multi-agent split:** Planner → Researcher → Calculator → Reviewer, with human approval before the final memo.
- [ ] **Observability:** add Langfuse or Phoenix traces and per-tool latency and cost dashboards.
- [ ] **Judge calibration:** hand-label 50 verdicts and report judge–human agreement.
- [ ] **Tool exposure:** expose the tools as an MCP server.

## Scope note

All companies, people, projects and data here are fictional and were written for this repository.

## Analyze a project folder

Install the document readers with `pip install -e ".[documents]"`. In Ubuntu,
point GenGeo to a folder containing the files for one project and start the API.

```bash
export GENGEO_PROJECT_DIR=/absolute/path/to/project
uvicorn gengeo.api:app --reload
```

```bash
curl -X POST http://localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question":"Compare the papers’ methods against the lab workbook and design report. Cite evidence and flag missing inputs or schedule dependencies.","max_steps":40}'
```

GenGeo can list sources, search across them, and read cited excerpts. It reads
text-bearing PDFs, Excel workbooks (.xlsx), CSV schedule exports, Markdown, and
plain text. Citations identify PDF pages, Excel sheet and row ranges, CSV
records, or text lines. Restart the API after changing the project files so
the index reflects the changes.

PDF ingestion reads embedded text. Scanned pages, drawing geometry, and native
scheduling files require a text or table export. Excel reads saved cell values
and formula results when present. It does not recalculate workbooks.
