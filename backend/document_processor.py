"""Ingestion layer of the RAG pipeline: parse -> chunk -> embed -> store in Pinecone."""
import io
from functools import lru_cache
from pathlib import Path

from langchain_core.documents import Document as LCDocument
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from backend.config import settings
from backend.llm_providers import get_embeddings

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}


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


def process_document(file_bytes: bytes, filename: str) -> int:
    """Parse, chunk and index a document. Returns the number of chunks stored."""
    chunks = split_into_chunks(load_pages(file_bytes, filename), filename)
    get_vector_store().add_documents(chunks)
    return len(chunks)
