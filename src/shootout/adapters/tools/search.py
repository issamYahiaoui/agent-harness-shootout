"""Keyword search over the fixture documents."""

import re
from dataclasses import dataclass
from pathlib import Path

_WORD = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)?")


@dataclass(frozen=True, slots=True)
class Document:
    id: str
    title: str
    text: str


def load_documents(directory: Path) -> list[Document]:
    documents: list[Document] = []
    for path in sorted(directory.glob("*.md")):
        lines = path.read_text(encoding="utf-8").strip().splitlines()
        title = lines[0].lstrip("# ").strip()
        body = " ".join(line.strip() for line in lines[1:] if line.strip())
        documents.append(Document(id=path.stem, title=title, text=body))
    return documents


def search(documents: list[Document], query: str, limit: int = 3) -> list[Document]:
    """Documents ranked by how many distinct query words they contain. Ties keep file order."""
    terms = set(_WORD.findall(query.casefold()))
    scored = [
        (len(terms & set(_WORD.findall(f"{doc.title} {doc.text}".casefold()))), position, doc)
        for position, doc in enumerate(documents)
    ]
    ranked = sorted((item for item in scored if item[0] > 0), key=lambda i: (-i[0], i[1]))
    return [doc for _, _, doc in ranked[:limit]]
