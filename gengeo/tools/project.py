"""Read-only evidence index for an explicitly selected project directory."""
from __future__ import annotations

import csv
import json
import logging
from itertools import count, islice
from pathlib import Path
from typing import Iterable, Sequence

from .retrieval import BM25, tokenize

logger = logging.getLogger(__name__)

FORMATS = {".pdf", ".xlsx", ".csv", ".txt", ".md"}


class ProjectEvidence:
    """Index source excerpts by filename and page, sheet/rows, or line range."""

    def __init__(self, directory: Path):
        root = directory.resolve(strict=True)
        if not root.is_dir():
            raise ValueError("Project path must be a directory")
        self.files: dict[str, str] = {}
        self.sections: dict[str, str] = {}
        self.sources: dict[str, str] = {}
        for path in sorted(root.rglob("*")):
            if path.suffix.lower() not in FORMATS or not path.is_file():
                continue
            if not path.resolve().is_relative_to(root):
                continue
            name = path.relative_to(root).as_posix()
            try:
                entries = self._load(path)
                sections = {f"{name}#{locator}": content for locator, content in entries if content.strip()}
                self.sections.update(sections)
                self.sources.update(dict.fromkeys(sections, name))
                self.files[name] = (f"{len(sections)} readable sections" if sections else
                                    "No readable text or values. Scanned PDFs require OCR.")
            except Exception as exc:
                logger.warning("Project source extraction failed for %s (%s)", name, type(exc).__name__)
                self.files[name] = f"Could not read source ({type(exc).__name__})"
        self.ids = list(self.sections)
        self.index = BM25([tokenize(f"{key} {self.sections[key]}") for key in self.ids])

    @staticmethod
    def _load(path: Path) -> list[tuple[str, str]]:
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            from pypdf import PdfReader

            entries = []
            for number, page in enumerate(PdfReader(path).pages, 1):
                content = page.extract_text() or ""
                entries.extend((f"page={number};part={offset // 1800 + 1}", content[offset:offset + 1800])
                               for offset in range(0, len(content), 1800))
            return entries
        if suffix == ".xlsx":
            from openpyxl import load_workbook

            workbook = load_workbook(path, read_only=True, data_only=True)
            try:
                return [entry for sheet in workbook.worksheets
                        for entry in ProjectEvidence._rows(sheet.iter_rows(values_only=True),
                                                          f"sheet={sheet.title};rows")]
            finally:
                workbook.close()
        with path.open(encoding="utf-8-sig", newline="") as stream:
            if suffix == ".csv":
                return ProjectEvidence._rows(csv.reader(stream, strict=True), "records")
            entries = []
            for number in count(1, 12):
                lines = list(islice(stream, 12))
                if not lines:
                    return entries
                entries.append((f"lines={number}-{number + len(lines) - 1}", "".join(lines)))

    @staticmethod
    def _rows(rows: Iterable[Sequence[object]], label: str) -> list[tuple[str, str]]:
        """Preserve row positions and cell order, repeating the first row as context."""
        rows = iter(rows)
        first = next(rows, None)
        if first is None:
            return []
        header = json.dumps(first, default=str, ensure_ascii=False)
        entries = [(f"{label}=1", header)]
        for number in count(2, 8):
            batch = list(islice(rows, 8))
            if not batch:
                break
            if any(any(value is not None and value != "" for value in row) for row in batch):
                data = "\n".join(f"{i}: {json.dumps(row, default=str, ensure_ascii=False)}"
                                 for i, row in enumerate(batch, number))
                entries.append((f"{label}={number}-{number + len(batch) - 1}", f"Row 1: {header}\n{data}"))
        return entries

    def inventory(self, offset: int = 0) -> str:
        if type(offset) is not int or offset < 0:
            return "ERROR: offset must be a nonnegative integer"
        page = list(islice(self.files.items(), offset, offset + 25))
        return json.dumps({"total": len(self.files), "offset": offset, "files": dict(page)}, ensure_ascii=False)

    def search(self, query: str, k: int = 5, source: str | None = None) -> str:
        if not isinstance(query, str) or type(k) is not int or not 1 <= k <= 10:
            return "ERROR: search requires a query string and k between 1 and 10"
        if source is not None and (not isinstance(source, str) or source not in self.files):
            return "ERROR: use a filename from the project inventory"
        scores = self.index.scores(tokenize(query))
        ranked = (self.ids[i] for i in sorted(range(len(scores)), key=lambda i: -scores[i]) if scores[i] > 0)
        matches = (key for key in ranked if source is None or self.sources[key] == source)
        return "\n\n".join(f"[{key}]\n{self.sections[key][:700]}" for key in islice(matches, k)) or "No matches."

    def read(self, citation: str, offset: int = 0) -> str:
        if not isinstance(citation, str) or citation not in self.sections:
            return "ERROR: use an exact citation returned by project search"
        if type(offset) is not int or offset < 0:
            return "ERROR: offset must be a nonnegative integer"
        content = self.sections[citation]
        end = offset + 2400
        more = f"\nNext offset: {end}" if end < len(content) else ""
        return f"[{citation}]\n{content[offset:end]}{more}"


