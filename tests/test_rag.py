"""Unit tests for the RAG pipeline and document processing (LLM + vector store are faked)."""
import pytest
from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from backend import document_processor, rag_pipeline


class FakeRetriever:
    def __init__(self, docs):
        self.docs = docs
        self.queries = []

    def invoke(self, query):
        self.queries.append(query)
        return self.docs


class FakeStore:
    def __init__(self, docs):
        self.retriever = FakeRetriever(docs)
        self.added = []

    def as_retriever(self, search_kwargs=None):
        return self.retriever

    def add_documents(self, docs, ids=None):
        self.added.extend(docs)
        self.ids = ids


def _doc(text, source, page=1):
    return Document(page_content=text, metadata={"source_file": source, "page": page})


@pytest.fixture()
def patch_rag(monkeypatch):
    def _apply(docs, answer):
        store = FakeStore(docs)
        monkeypatch.setattr(rag_pipeline, "get_vector_store", lambda: store)
        monkeypatch.setattr(rag_pipeline, "get_llm", lambda: FakeListChatModel(responses=[answer]))
        return store
    return _apply


def test_answer_with_citations(patch_rag):
    docs = [_doc("Employees get 25 days leave.", "hr_policy.pdf"),
            _doc("Leave must be approved.", "hr_policy.pdf", 2),
            _doc("Remote work up to 2 days.", "remote.md")]
    patch_rag(docs, "Employees get 25 days of annual leave [hr_policy.pdf].")

    result = rag_pipeline.ask_question("How many leave days?")

    assert result["was_answered"] is True
    # remote.md was retrieved but not cited, so it is not listed as a source
    assert result["sources"] == ["hr_policy.pdf"]
    assert "25 days" in result["answer"]
    assert result["response_time_ms"] >= 0


def test_not_found_answer_has_no_sources(patch_rag):
    patch_rag([_doc("Irrelevant text", "x.pdf")], rag_pipeline.NOT_FOUND_MESSAGE)
    result = rag_pipeline.ask_question("What is the CEO's shoe size?")
    assert result["was_answered"] is False
    assert result["sources"] == []


def test_no_retrieved_docs_is_unanswered(patch_rag):
    patch_rag([], "Some made-up answer")
    result = rag_pipeline.ask_question("anything")
    assert result["was_answered"] is False
    assert result["sources"] == []


def test_format_context_labels_sources():
    ctx = rag_pipeline.format_context([_doc("abc", "a.pdf", 3)])
    assert "[a.pdf, page 3]" in ctx and "abc" in ctx
    assert rag_pipeline.format_context([]) == "(no relevant documents found)"


def test_prompt_contains_guardrails():
    msgs = rag_pipeline.PROMPT.format_messages(context="CTX", question="Q?")
    system = msgs[0].content
    assert "ONLY using the document context" in system
    assert rag_pipeline.NOT_FOUND_MESSAGE in system
    assert "CTX" in system and msgs[1].content == "Q?"


def test_text_document_is_chunked_and_tagged(monkeypatch):
    store = FakeStore([])
    monkeypatch.setattr(document_processor, "get_vector_store", lambda: store)
    text = ("Company policy paragraph. " * 100).encode()

    n = document_processor.process_document(text, "policy.txt")

    assert n == len(store.added) > 1
    assert all(c.metadata["source_file"] == "policy.txt" for c in store.added)
    assert all(len(c.page_content) <= 500 for c in store.added)
    # Stable IDs: re-uploading the same file overwrites instead of duplicating
    assert store.ids == document_processor.chunk_ids("policy.txt", n)
    assert len(set(store.ids)) == n


def test_seed_sample_documents(monkeypatch):
    store = FakeStore([])
    monkeypatch.setattr(document_processor, "get_vector_store", lambda: store)
    seeded = document_processor.seed_sample_documents()
    assert set(seeded) == {"employee_leave_policy.md", "it_security_guidelines.md",
                           "travel_expense_policy.pdf"}
    assert all(n > 0 for n in seeded.values())


def test_unsupported_and_empty_files_rejected():
    with pytest.raises(document_processor.UnsupportedFileError):
        document_processor.load_pages(b"data", "image.png")
    with pytest.raises(document_processor.UnsupportedFileError):
        document_processor.load_pages(b"   ", "empty.txt")


def test_labels_and_float_pages():
    # Pinecone returns page numbers as floats; only PDFs show a page.
    assert rag_pipeline._label(_doc("x", "a.pdf", 2.0)) == "[a.pdf, page 2]"
    assert rag_pipeline._label(_doc("x", "notes.md", 1.0)) == "[notes.md]"


def test_cited_sources_falls_back_to_retrieved():
    docs = [_doc("a", "a.md"), _doc("b", "b.md")]
    assert rag_pipeline.cited_sources("Answer [b.md].", docs) == ["b.md"]
    assert rag_pipeline.cited_sources("Answer with no brackets.", docs) == ["a.md", "b.md"]
