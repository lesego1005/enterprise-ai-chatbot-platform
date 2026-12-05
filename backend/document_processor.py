"""Ingestion layer of the RAG pipeline: parse -> chunk -> embed -> store in Pinecone."""
import hashlib
import io
import logging
from functools import lru_cache
from pathlib import Path

from langchain_core.documents import Document as LCDocument
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from backend.config import settings
from backend.llm_providers import get_embeddings

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}
SAMPLE_DOCS_DIR = Path(__file__).resolve().parents[1] / "data" / "sample_docs"
logger = logging.getLogger("chatbot")


class UnsupportedFileError(ValueError):
    pass


def load_pages(file_bytes: bytes, filename: str) -> list[LCDocument]:
    """Turn an uploaded file into LangChain documents (one per PDF page, or one for text)."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileError(
            f"Unsupported file type '{ext}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(file_bytes))
        pages = [
            LCDocument(page_content=text, metadata={"page": i + 1})
            for i, page in enumerate(reader.pages)
            if (text := (page.extract_text() or "").strip())
        ]
    else:
        text = file_bytes.decode("utf-8", errors="ignore").strip()
        pages = [LCDocument(page_content=text, metadata={"page": 1})] if text else []

    if not pages:
        raise UnsupportedFileError(
            f"No extractable text found in '{filename}'. Scanned PDFs need OCR first."
        )
    return pages


def split_into_chunks(pages: list[LCDocument], filename: str) -> list[LCDocument]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap
    )
    chunks = splitter.split_documents(pages)
    for chunk in chunks:
        chunk.metadata["source_file"] = filename
    return chunks


@lru_cache(maxsize=1)
def get_vector_store():
    """Connect to Pinecone (creating the serverless index on first use) and return the store."""
    from langchain_pinecone import PineconeVectorStore
    from pinecone import Pinecone, ServerlessSpec

    pc = Pinecone(api_key=settings.pinecone_api_key)
    name = settings.index_name
    if name not in pc.list_indexes().names():
        pc.create_index(
            name=name,
            dimension=settings.embedding_dimension,
            metric="cosine",
            spec=ServerlessSpec(cloud=settings.pinecone_cloud, region=settings.pinecone_region),
        )
    else:
        existing = pc.describe_index(name).dimension
        if existing != settings.embedding_dimension:
            raise RuntimeError(
                f"Pinecone index '{name}' has dimension {existing}, but {settings.llm_provider} "
                f"embeddings need {settings.embedding_dimension}. Use a different "
                "PINECONE_INDEX_NAME (or leave it empty for the per-provider default)."
            )

    return PineconeVectorStore(index=pc.Index(name), embedding=get_embeddings())


def chunk_ids(filename: str, count: int) -> list[str]:
    """Stable vector IDs, so re-indexing a file overwrites its chunks instead of duplicating them."""
    stem = hashlib.sha1(filename.encode("utf-8")).hexdigest()[:16]
    return [f"{stem}-{i}" for i in range(count)]


def process_document(file_bytes: bytes, filename: str) -> int:
    """Parse, chunk and index a document. Returns the number of chunks stored."""
    chunks = split_into_chunks(load_pages(file_bytes, filename), filename)
    get_vector_store().add_documents(chunks, ids=chunk_ids(filename, len(chunks)))
    return len(chunks)


def seed_sample_documents() -> dict[str, int]:
    """Index the bundled sample documents. Idempotent thanks to stable IDs.

    Used by the hosted demo so a fresh container (or a recreated Pinecone index) always
    has a working knowledge base without anyone uploading files by hand.
    """
    indexed = {}
    for path in sorted(SAMPLE_DOCS_DIR.iterdir()):
        if path.suffix.lower() in SUPPORTED_EXTENSIONS:
            indexed[path.name] = process_document(path.read_bytes(), path.name)
    logger.info("Seeded sample documents: %s", indexed)
    return indexed
