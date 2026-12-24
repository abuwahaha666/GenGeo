# GenGeo Engineering AI Agent MVP

Planning date: November 21, 2026, America/Chicago.
Sprint: November 21-December 20, 2026 inclusive (30 days).
This change is documentation only; the next milestone implements one task.

## Existing foundation and scope

GenGeo already contains a framework-free single-agent JSON-action loop, a small
Tool registry, retrieval, read-only SQL and deterministic geotechnical calculators.
It also has a FastAPI entry point, ScriptedChat tests and five evaluation tasks.
These are source-inspection findings, not verified runtime results.

Extend this package with one local CSV workflow. Keep retrieval and settlement
analysis intact, but do not require them for CSV analysis. No new agent framework,
frontend, multi-agent system, cloud service or general-purpose code execution.
The README's broader roadmap is outside this sprint.

MVP acceptance: one user request invokes inspection, statistics and plotting,
produces CSV/PNG/Markdown artifacts plus execution logging, handles errors and is
evaluated against at least 15 benchmark tasks. Existing retrieval/SQL/calculation
tools alone do not satisfy the CSV inspection/statistics/plotting requirement.

## First end-to-end task

Request: "Inspect temperature.csv, summarize temperature_C, count readings above
21 degrees Celsius, plot temperature against time_s, and save the results."

Input contract:

- Local comma-delimited UTF-8 CSV with optional BOM and exactly two unique
  headers, time_s and temperature_C, in either order.
- At least two rows; every cell is finite numeric data. Reject blank, text,
  extra/missing cells, NaN and infinity with row/column context.
- Time is nonnegative and strictly increasing; do not silently sort/deduplicate.
- Units are seconds and Celsius as declared by headers; no inferred conversion.
- Threshold must be an explicit finite Celsius value. No invented default.
- Input is read-only; output is a fresh directory under the configured run root.

Planned fixture, not yet created:

```csv
time_s,temperature_C
0,18
1,20
2,22
```

At threshold 21: count 3, mean 20 C, sample standard deviation 2 C, minimum 18 C,
maximum 22 C and one exceedance. Exceedance means strictly greater than threshold.
Sample standard deviation = sqrt(sum((x - mean)^2)/(n - 1)). Keep full precision
in calculations, export with 17 significant digits, display 6 significant digits
in Markdown, and reject nonfinite computed results.

Planned baseline command (not available yet):

```text
python -m gengeo.csv_workflow --input data/csv/temperature.csv --threshold-c 21 --output-dir runs/demo-001
```

| Artifact | Required content |
| --- | --- |
| summary.csv | One row: count, mean_C, sample_std_C, min_C, max_C, threshold_C, exceedance_count |
| temperature.png | Time-temperature series, labeled axes/units, legend and threshold line |
| report.md | Request, inspection findings, result table, formulas, units, assumptions, warnings, provenance and relative artifact links |
| execution.log | Run ID, tool/timestamp/duration/status events, parameters, input checksum, output paths and errors |

Success requires all artifacts, exit code 0 and unchanged input bytes. CSV and
Markdown values must agree at their declared display precision. Reports record
input SHA-256, Python/dependency versions and calculation conventions.

## Minimal architecture and integration

```text
Structured CLI -> validated request -> one fixed workflow
                                      inspect_csv
                                      analyze_statistics
                                      plot_temperature
                                      CSV/Markdown export + execution log
Later: user text -> existing single Agent + three Tool wrappers -> same functions
```

| Component | Contract |
| --- | --- |
| inspect_csv(path) | Validate data; return rows plus schema/count/checksum metadata |
| analyze_statistics(rows, threshold_c) | Return structured descriptive statistics and exceedance count |
| plot_temperature(rows, threshold_c, path) | Write PNG with noninteractive Matplotlib Agg; return path |
| CSV workflow | Run ordered tools, own output directory/logging/export, return verified artifact paths |
| Agent integration | Use existing Agent with only CSV tools for this task; validate arguments and required sequence |

The structured CLI proves deterministic behavior first; it does not by itself
complete the natural-language agent requirement. Integrate the existing agent
next, without adding a second agent or changing the default retrieval workflow.
Build CSV-only tools independently: current build_tools initializes retrieval
and SQL, which the CSV task should not need. Tool wrappers can retain run-local
validated data/results so the model references handles rather than resubmitting
or editing rows. Require inspection before statistics, statistics before plotting,
and verified exports before returning success. Export after all required stages
succeed, using code-generated content rather than model-written numbers.

Proposed additions, not files created in this step:

```text
gengeo/tools/csv_analysis.py  # three ordinary deterministic functions
gengeo/csv_workflow.py       # CLI, request/results, coordinator, export/logging
 tests/test_csv_workflow.py  # numerical, validation and artifact checks
 data/csv/                  # tiny fixed fixtures
 eval/csv_tasks.jsonl        # 15 fixed benchmark definitions
 eval/run_csv_eval.py        # deterministic artifact/trace checks
 runs/                      # generated run directories
```

Use existing Tool and Agent types for integration; avoid a new registry or
framework. Add Matplotlib to pyproject.toml only when plotting is implemented.
Existing API and dependencies remain; no API expansion is necessary for the MVP.

## Error handling and verification

Initialize logging after safely creating a fresh output directory and before
reading input. Reject missing/unreadable files, invalid data/thresholds and
plot/export failures; stop the workflow and return nonzero status. If output
setup fails, use stderr. Record tracebacks for unexpected exceptions. Label
partial runs failed and do not return successful artifact lists or reports.

Current in-memory Step traces are useful but lack the required durable timings
and file provenance. Add a small logging boundary around the CSV tools/workflow.
Current Agent handling of TypeError is not complete CSV error handling.

Use independent expected values with absolute and relative tolerance 1e-9.
Check CSV schema, Markdown consistency/links, decoded PNG dimensions, actual
series/threshold values, logs and unchanged input checksum. Visually inspect the
first PNG; do not demand PNG byte identity across environments. Include focused
integration checks for unwritable output and simulated plotting failures.

## Milestones and exit evidence

| Dates | Milestone and exit evidence |
| --- | --- |
| Nov 21 | Inspect existing project; create these three planning files only |
| Nov 22-26 | Deterministic vertical slice: one CLI call produces all artifacts and matches hand oracle |
| Nov 27-Dec 2 | Validation, durable logging and failure/artifact checks pass; existing tests rerun |
| Dec 3-8 | Existing Agent invokes all three CSV tools from a user request; missing fields and unsupported tasks handled |
| Dec 9-14 | Execute 15 CSV benchmark tasks; save per-case evidence and aggregate results |
| Dec 15-18 | Fix failures, rerun cases/suite and document reproducible setup/demo |
| Dec 19-20 | Clean-environment demo, 15/15 CSV cases pass, evidence bundle and final progress record |

## Benchmark plan

Keep the five existing geotechnical tasks unchanged. Add these 15 CSV tasks;
existing tasks do not substitute for CSV artifact coverage. Freeze fixtures and
independently checked expectations before evaluating. Evaluate the final agent
entry point, including tool sequence and artifacts; direct tool tests diagnose
failures. ScriptedChat is an offline integration check, not a live-agent score.

| ID | Task | Expected behavior |
| --- | --- | --- |
| C01 | 18,20,22 C; threshold 21 | Mean 20, sample std 2, one exceedance; all artifacts |
| C02 | Constant 20,20,20 C; threshold 20 | Std 0, zero exceedances; valid flat plot |
| C03 | -3,-2,-1 C; threshold -2 | Mean -2, std 1, one exceedance |
| C04 | 10,14 C; threshold 14 | Mean 12, sample std sqrt(8), zero exceedances |
| C05 | 0.1,0.2,0.3 C; threshold 0.2 | Mean 0.2, std 0.1 within tolerance; one exceedance |
| C06 | BOM and reversed header order | Accept by name; C01 results |
| C07 | Missing file | Actionable file error; failed log and nonzero status |
| C08 | Headers without data | Insufficient-data error; no success report |
| C09 | One data row | Insufficient-data error for sample std |
| C10 | Wrong/missing/duplicate header | Schema error; no inferred mapping |
| C11 | Blank/text temperature | Row/column error; no dropped rows |
| C12 | NaN/infinity cell | Nonfinite-value error |
| C13 | Duplicate/decreasing/negative time | Validation error; no silent sorting |
| C14 | User omits threshold | Ask for threshold before analysis starts |
| C15 | Existing output directory | Refuse overwrite; existing contents unchanged |

Each valid case requires correct numbers, all files, correct plotted values,
provenance, complete logs and preserved input. Error cases require explicit
failure; clarification must not start analysis. Save requests, fixture paths,
expected/actual results, model/config/version, tool trace, artifact paths and
failure reasons to evaluation_results.csv and evaluation_report.md. Target 15/15
before delivery; publish actual passed/total counts and all unresolved failures.
Use deterministic artifact verifiers for these cases. The existing grader's
numeric-text fallback and optional LLM judge alone cannot verify generated files.
