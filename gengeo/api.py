"""FastAPI service.  uvicorn gengeo.api:app --reload"""
from __future__ import annotations

from dataclasses import asdict
from functools import lru_cache
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .agent import Agent, NaiveRAG
from .llm import ModelConfigurationError, OpenAICompatibleChat
from .tools import build_tools
from .tools.project import ProjectEvidence
from .tools.retrieval import HybridRetriever

app = FastAPI(title="GenGeo", version="0.1.0")


class AskRequest(BaseModel):
    question: str
    mode: str = "agent"  # "agent" | "naive"
    max_steps: int | None = Field(default=None, ge=1, le=120)


@lru_cache
def _components():
    llm = OpenAICompatibleChat()
    retriever = HybridRetriever()
    folder = os.getenv("GENGEO_PROJECT_DIR")
    project = ProjectEvidence(Path(folder)) if folder else None
    return retriever, build_tools(retriever, project=project), llm


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask")
def ask(req: AskRequest):
    try:
        retriever, tools, llm = _components()
    except ModelConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    runner = Agent(llm, tools, max_steps=req.max_steps) if req.mode == "agent" else NaiveRAG(llm, retriever)
    return asdict(runner.run(req.question))
