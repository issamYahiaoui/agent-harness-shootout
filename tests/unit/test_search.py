from shootout.adapters.tools.mcp_toolbox import FIXTURES
from shootout.adapters.tools.search import Document, load_documents, search


def test_ranks_by_distinct_matching_words() -> None:
    docs = [
        Document("a", "Alpha", "one two"),
        Document("b", "Beta", "one two three"),
        Document("c", "Gamma", "nothing"),
    ]
    assert [d.id for d in search(docs, "one two three")] == ["b", "a"]
    assert search(docs, "zzz") == []
    assert len(search(docs, "one", limit=1)) == 1


def test_fixture_documents_answer_the_suite() -> None:
    docs = load_documents(FIXTURES / "docs")
    assert search(docs, "Kestrel founded")[0].id == "history"
    assert search(docs, "inventory API")[0].id == "api"
    assert search(docs, "warehouse capacity pallets")[0].id == "warehouses"
