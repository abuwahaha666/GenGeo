"""Project evidence regression tests use original, small engineering examples."""
import json

from openpyxl import Workbook
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from gengeo.agent import Agent
from gengeo.llm import ScriptedChat
from gengeo.tools import build_tools
from gengeo.tools.project import ProjectEvidence


def test_project_file_evidence_and_long_agent_run(tmp_path):
    (tmp_path / "paper.md").write_text("Oedometer consolidation method", encoding="utf-8")
    (tmp_path / "schedule.csv").write_text("Activity,Day\nExcavation,12\n", encoding="utf-8")
    book = Workbook()
    book.active.title = "Lab"
    book.active.append(["Sample", "Moisture (%)"])
    book.active.append(["B2", 22])
    book.save(tmp_path / "experiment.xlsx")
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.write(tmp_path / "scanned-plan.pdf")
    plan = PdfWriter()
    page = plan.add_blank_page(width=400, height=400)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
    })
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 12 Tf 20 100 Td (Foundation width 20 ft) Tj ET")
    page[NameObject("/Contents")] = content
    plan.write(tmp_path / "design.pdf")

    project = ProjectEvidence(tmp_path)
    assert "require OCR" in project.inventory()
    assert "[design.pdf#page=1;part=1]" in project.search("foundation width")
    assert "[paper.md#lines=1-1]" in project.search("oedometer")
    assert "[schedule.csv#records=2-2]" in project.search("excavation")
    citation = "experiment.xlsx#sheet=Lab;rows=2-2"
    assert citation in project.search("moisture", source="experiment.xlsx")
    assert '["B2", 22]' in project.read(citation)
    assert project.read("../outside.txt").startswith("ERROR")

    # Repeat an inexpensive operation to isolate and test the step budget.
    search = json.dumps({"action": "search_project", "args": {"query": "consolidation"}})
    final = json.dumps({"final": {"answer": "Method located.", "citations": ["paper.md#lines=1-1"]}})
    model = ScriptedChat([search] * 31 + [final])
    result = Agent(model, build_tools(project=project), max_steps=40).run("Find a method.")
    assert result.stopped_reason == "final"
    assert len(result.steps) == 32
    assert "Oedometer" in result.steps[30].observation



def test_ask_uses_configured_project_and_request_budget(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from gengeo import api

    (tmp_path / "report.txt").write_text("Groundwater observations", encoding="utf-8")
    monkeypatch.setenv("GENGEO_PROJECT_DIR", str(tmp_path))
    search = json.dumps({"action": "search_project", "args": {"query": "groundwater"}})
    final = json.dumps({"final": {"answer": "Evidence found.", "citations": ["report.txt#lines=1-1"]}})
    monkeypatch.setattr(api, "OpenAICompatibleChat", lambda: ScriptedChat([search] * 31 + [final]))
    api._components.cache_clear()
    try:
        client = TestClient(api.app)
        response = client.post("/ask", json={"question": "Find groundwater evidence", "max_steps": 40})
        assert response.status_code == 200
        result = response.json()
        assert result["stopped_reason"] == "final"
        assert len(result["steps"]) == 32
        assert "Groundwater observations" in result["steps"][0]["observation"]
        assert client.post("/ask", json={"question": "test", "max_steps": 121}).status_code == 422
    finally:
        api._components.cache_clear()
