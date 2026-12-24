import json

import pytest

from data.seed_db import seed
from eval.grader import grade
from eval.run_eval import load_tasks
from gengeo.agent import Agent, AgentResult, Step
from gengeo.llm import ScriptedChat
from gengeo.tools import build_tools, geocalc, sql
from gengeo.tools.retrieval import HybridRetriever

LAYERS = [{"top_ft": 0, "bottom_ft": 10, "gamma_pcf": 120}, {"top_ft": 10, "bottom_ft": 30, "gamma_pcf": 112}]


@pytest.fixture(scope="session")
def db(tmp_path_factory):
    return seed(tmp_path_factory.mktemp("db") / "t.sqlite")


@pytest.fixture(scope="session")
def retriever():
    return HybridRetriever(embed_model="")  # BM25 only, no network


# ---------- calculators (hand-checked golden values) ----------
def test_effective_stress():
    assert geocalc.effective_stress(LAYERS, 20, 8)["effective_stress_psf"] == pytest.approx(1571.2)


def test_settlement_oc_two_part():
    r = geocalc.consolidation_settlement(20, 1.05, 0.42, 1571.2, 1136.36, cr=0.06, sigma_p_psf=1650)
    assert r["case"] == "OC, final stress > preconsolidation"
    assert r["settlement_in"] == pytest.approx(10.73, abs=0.01)


def test_time_double_drainage():
    assert geocalc.time_to_consolidation(90, 20, 0.05, True)["time_years"] == pytest.approx(4.64, abs=0.01)


# ---------- retrieval & sql ----------
def test_retrieval_surfaces_revision_status(retriever):
    hits = retriever.search("design groundwater depth piezometer", k=3)
    assert hits[0].doc_id == "GIR-2041-RevB"
    assert "CURRENT" in hits[0].status


def test_sql_is_read_only(db):
    assert sql.run_query(db, "DELETE FROM consolidation_tests").startswith("ERROR")
    out = sql.run_query(db, "SELECT cc FROM consolidation_tests WHERE sample_id='B2-ST4'")
    assert "0.42" in out


# ---------- agent loop: golden trajectory for T1 ----------
def _act(action, **args):
    return json.dumps({"thought": "", "action": action, "args": args})


GOLDEN_T1 = [
    _act("search_docs", query="groundwater depth subsurface profile unit weight"),
    _act("sql_query", query="SELECT * FROM consolidation_tests WHERE sample_id='B2-ST4'"),
    _act("search_docs", query="structural loads mat dimensions net bearing pressure"),
    _act("calculate", function="effective_stress", layers=LAYERS, depth_ft=20, gwt_ft=8),
    _act("calculate", function="stress_increase_2to1", q_psf=1500, b_ft=100, l_ft=200, z_ft=20),
    _act("calculate", function="consolidation_settlement", h_ft=20, e0=1.05, cc=0.42,
         sigma0_psf=1571.2, delta_sigma_psf=1136.36, cr=0.06, sigma_p_psf=1650),
    json.dumps({"thought": "done", "final": {
        "answer": "Settlement is about 10.7 in (OC clay, final stress exceeds 1650 psf), which exceeds the 4.0 in limit.",
        "key_values": {"sigma0_psf": 1571.2, "delta_sigma_psf": 1136.36, "settlement_in": 10.73},
        "citations": ["GIR-2041-RevB", "SLM-2041-03", "consolidation_tests"]}}),
]


def test_agent_golden_trajectory(retriever, db):
    llm = ScriptedChat(GOLDEN_T1)
    res = Agent(llm, build_tools(retriever, db)).run("T1")
    assert res.stopped_reason == "final"
    assert len(res.steps) == 7
    assert "10.73" in res.steps[5].observation  # calculator output fed back to the model
    assert res.key_values["settlement_in"] == 10.73


def test_agent_recovers_from_bad_json(retriever, db):
    llm = ScriptedChat(["not json", json.dumps({"final": {"answer": "ok", "key_values": {}, "citations": []}})])
    res = Agent(llm, build_tools(retriever, db)).run("q")
    assert res.answer == "ok" and res.steps[0].observation.startswith("FORMAT ERROR")


def test_agent_step_budget(retriever, db):
    llm = ScriptedChat([_act("search_docs", query="x")] * 3)
    res = Agent(llm, build_tools(retriever, db), max_steps=3).run("q")
    assert res.stopped_reason == "max_steps"


# ---------- grader: golden passes, trap answer fails ----------
def test_grader_golden_vs_trap():
    task = next(t for t in load_tasks() if t["id"] == "T1-settlement")
    judge = ScriptedChat(['{"met": true}'] * 2)
    golden = AgentResult("10.7 in exceeds 4.0 in", {"sigma0_psf": 1571.2, "delta_sigma_psf": 1136.36,
                                                   "settlement_in": 10.73}, ["GIR-2041-RevB#0"])
    golden.steps.append(Step("", "calculate",
                             {"function": "consolidation_settlement", "sigma_p_psf": 1650},
                             '{"case": "OC, final stress > preconsolidation"}'))
    assert grade(task, golden, judge)["score"] == 1.0

    # Agent that used superseded Rev A (GWT 15 ft, Cc 0.36) -> 8.21 in
    trap = AgentResult("8.2 in", {"sigma0_psf": 2008.0, "delta_sigma_psf": 1136.36, "settlement_in": 8.21},
                       ["GIR-2041-RevA#1"])
    g = grade(task, trap, ScriptedChat(['{"met": false}'] * 2))
    failed = {v["id"] for v in g["verifiers"] if not v["met"]}
    assert {"v1", "v3", "v6", "v7"} <= failed and g["score"] < 0.2


def test_time90_grades_executed_tool_evidence():
    task = next(task for task in load_tasks() if task["id"] == "T2-time90")
    lookup = Step("", "sql_query", {"query": "SELECT sample_id, cv_ft2_per_day FROM consolidation_tests"},
                  "sample_id | cv_ft2_per_day\nB2-ST4 | 0.050")
    calculation = Step("", "calculate", {
        "function": "time_to_consolidation", "u_percent": 90, "h_ft": 20,
        "double_drainage": True, "cv_ft2_per_day": 0.05,
    }, '{"Hdr_ft": 10.0, "time_days": 1696.0, "time_years": 4.64}')
    result = AgentResult("About 4.64 years.", {"time_years": 4.64}, [], [lookup, calculation])
    assert [check["met"] for check in grade(task, result, None)["verifiers"]] == [True, True, True]

    result.steps = [calculation, lookup]
    assert [check["met"] for check in grade(task, result, None)["verifiers"]] == [True, True, False]

    result.steps = []
    result.answer = "Double drainage, 10 ft path, cv = 0.05 ft²/day from B2-ST4."
    assert [check["met"] for check in grade(task, result, None)["verifiers"]] == [True, False, False]


def test_eval_preserves_completed_case_after_provider_error(tmp_path, monkeypatch, capsys):
    import sys

    import httpx

    from eval import run_eval

    request = httpx.Request("POST", "https://provider.example/chat", headers={"Authorization": "Bearer fake-key"})
    response = httpx.Response(400, request=request, json={"error": {"message": "Invalid input for fake-key"}})

    class FailingRunner:
        def run(self, question):
            if question == "second":
                response.raise_for_status()
            return AgentResult("First result", {}, [])

    tasks = [{"id": prompt, "prompt": prompt} for prompt in ("first", "second")]
    monkeypatch.setattr(sys, "argv", ["run_eval", "--modes", "agent", "--no-judge", "--out", str(tmp_path)])
    monkeypatch.setattr(run_eval, "load_tasks", lambda: tasks)
    monkeypatch.setattr(run_eval, "OpenAICompatibleChat", lambda: None)
    monkeypatch.setattr(run_eval, "HybridRetriever", lambda: None)
    monkeypatch.setattr(run_eval, "build_tools", lambda _: {})
    monkeypatch.setattr(run_eval, "Agent", lambda *_: FailingRunner())
    monkeypatch.setattr(run_eval, "grade", lambda task, *_: {"task_id": task["id"], "score": 1.0})

    with pytest.raises(SystemExit) as failure:
        run_eval.main()

    assert failure.value.code == 1
    saved = (tmp_path / "agent.jsonl").read_text().splitlines()
    assert len(saved) == 1
    assert json.loads(saved[0])["task_id"] == "first"
    assert "Invalid input for [redacted]" in capsys.readouterr().err
    assert "fake-key" not in (tmp_path / "error.txt").read_text()
    assert not (tmp_path / "report.md").exists()
