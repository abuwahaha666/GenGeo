"""Tool registry exposed to the agent."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ..config import settings
from . import geocalc, sql
from .project import ProjectEvidence
from .retrieval import HybridRetriever, format_hits


@dataclass
class Tool:
    name: str
    description: str
    args_schema: str
    fn: Callable[..., str]


def build_tools(retriever: HybridRetriever | None = None, db_path: Path | None = None, *, project: ProjectEvidence | None = None) -> dict[str, Tool]:
    retriever = retriever or HybridRetriever()
    db_path = db_path or settings.db_path

    def search_docs(query: str, k: int = 4) -> str:
        return format_hits(retriever.search(query, k=int(k)))

    def read_document(doc_id: str) -> str:
        return retriever.get_document(doc_id) or f"ERROR: unknown doc_id {doc_id!r}"

    def sql_query(query: str) -> str:
        return sql.run_query(db_path, query)

    def calculate(function: str, **kwargs) -> str:
        fn = geocalc.CALCULATORS.get(function)
        if fn is None:
            return f"ERROR: unknown function {function!r}; choose from {list(geocalc.CALCULATORS)}"
        try:
            return json.dumps(fn(**kwargs))
        except (TypeError, ValueError) as e:
            return f"ERROR: {e}"

    tools = [
        Tool("search_docs", "Hybrid keyword/semantic search over project documents. Results show doc status "
             "(CURRENT / SUPERSEDED) and date.", '{"query": str, "k": int (optional, default 4)}', search_docs),
        Tool("read_document", "Read a full document by doc_id.", '{"doc_id": str}', read_document),
        Tool("sql_query", "Read-only SQL over the lab/boring database. Schema:\n" + sql.schema(db_path),
             '{"query": str}', sql_query),
        Tool("calculate", "Deterministic geotechnical calculators. functions: "
             "effective_stress(layers=[{top_ft,bottom_ft,gamma_pcf}], depth_ft, gwt_ft); "
             "stress_increase_2to1(q_psf, b_ft, l_ft, z_ft). Read the foundation bearing depth and "
             "the evaluation depth from the project evidence. With both depths measured positive down "
             "from the same datum, z_ft = evaluation depth - foundation bearing depth. "
             "When evaluating at a layer midpoint, use the midpoint depth from that datum. "
             "For example, a mat bearing at grade and a layer from 6 to 18 ft below grade give z_ft=12; "
             "a mat bearing 2 ft below grade with the same layer gives z_ft=10. "
             "consolidation_settlement(h_ft, e0, cc, sigma0_psf, delta_sigma_psf, cr?, sigma_p_psf?); "
             "time_to_consolidation(u_percent, h_ft, cv_ft2_per_day, double_drainage). "
             "Use the full consolidating layer thickness for h_ft. The calculator halves it internally for double drainage.",
             '{"function": str, ...function kwargs}', calculate),
    ]
    if project is not None:
        tools.extend([
            Tool("list_project_sources", "List project filenames and extraction status, 25 at a time.",
                 '{"offset": int (optional)}', project.inventory),
            Tool("search_project", "Find relevant excerpts across project files. Use source to search one filename.",
                 '{"query": str, "k": int (optional), "source": str (optional)}', project.search),
            Tool("read_project_evidence", "Read an excerpt by its exact citation. Use next offset when shown.",
                 '{"citation": str, "offset": int (optional)}', project.read),
        ])
    return {t.name: t for t in tools}
