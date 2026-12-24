from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=False, interpolate=False)
OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-5.4-mini"


@dataclass(frozen=True)
class Settings:
    llm_base_url: str = os.getenv("GENGEO_LLM_BASE_URL", "")
    llm_model: str = os.getenv("GENGEO_LLM_MODEL", DEFAULT_MODEL)
    judge_model: str = os.getenv("GENGEO_JUDGE_MODEL", os.getenv("GENGEO_LLM_MODEL", DEFAULT_MODEL))
    embed_model: str | None = os.getenv("GENGEO_EMBED_MODEL")  # None = BM25 only
    corpus_dir: Path = field(default_factory=lambda: Path(os.getenv("GENGEO_CORPUS", ROOT / "data" / "corpus")))
    db_path: Path = field(default_factory=lambda: Path(os.getenv("GENGEO_DB", ROOT / "data" / "hpg2041.sqlite")))
    max_steps: int = int(os.getenv("GENGEO_MAX_STEPS", "15"))
    chunk_chars: int = 900
    chunk_overlap: int = 150


settings = Settings()
