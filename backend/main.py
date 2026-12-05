"""FastAPI backend: chat, document ingestion and KPI analytics endpoints."""
import json
import logging
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from backend import document_processor, rag_pipeline
from backend.config import settings
from backend.database import Conversation, Document, SessionLocal, get_db, init_db

logger = logging.getLogger("chatbot")


def seed_knowledge_base() -> None:
    """Index the sample documents (hosted demo) and register them in the document table."""
    try:
        seeded = document_processor.seed_sample_documents()
    except Exception:  # never block startup on an upstream hiccup
        logger.exception("Seeding sample documents failed")
        return
    db = SessionLocal()
    try:
        known = {name for (name,) in db.query(Document.filename).all()}
        db.add_all(Document(filename=name, chunk_count=n)
                   for name, n in seeded.items() if name not in known)
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if settings.seed_sample_docs and settings.ai_configured:
        # In the background, so the app is reachable while embeddings are computed.
        threading.Thread(target=seed_knowledge_base, daemon=True).start()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="RAG-based enterprise chatbot with audit logging and outcome KPI tracking.",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ── Request models ────────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    session_id: str = "default"


class RatingRequest(BaseModel):
    conversation_id: int
    score: float = Field(..., ge=1, le=5)


def require_ai_configured() -> None:
    if not settings.ai_configured:
        raise HTTPException(
            status_code=503,
            detail=f"AI services not configured: set {' and '.join(settings.missing_keys)} in .env",
        )


class RateLimiter:
    """Sliding one-hour window per key. In-memory: fine for a single-instance demo."""

    def __init__(self):
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_s: int = 3600) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > window_s:
                hits.popleft()
            if len(hits) >= limit:
                return False
            hits.append(now)
            return True


limiter = RateLimiter()


def demo_rate_limit(req: "ChatRequest") -> None:
    """Protect the shared free-tier API quota when the app is public."""
    if not settings.demo_mode:
        return
    if not limiter.allow(f"session:{req.session_id}", settings.demo_questions_per_session):
        raise HTTPException(status_code=429, detail="Demo limit reached for this session. "
                            "Please try again in an hour, or run the project locally.")
    if not limiter.allow("global", settings.demo_questions_global):
        raise HTTPException(status_code=429, detail="The public demo is busy right now. "
                            "Please try again later.")


def require_uploads_enabled() -> None:
    if settings.demo_mode:
        raise HTTPException(status_code=403, detail="Uploads are disabled in the public demo. "
                            "Run the project locally to index your own documents.")


def upstream_error(exc: Exception, what: str) -> HTTPException:
    """Turn an OpenAI / Gemini / Pinecone failure into a clear HTTP error."""
    text = str(exc)
    if "429" in text or "RESOURCE_EXHAUSTED" in text or "rate limit" in text.lower():
        return HTTPException(
            status_code=429,
            detail=f"{settings.llm_provider} rate limit reached (free-tier quota). "
                   "Wait a minute and try again.",
        )
    logger.exception("%s failed", what)
    return HTTPException(status_code=502, detail=f"{what} error: {text}")


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "app": settings.app_name,
        "ai_configured": settings.ai_configured,
        "missing_keys": settings.missing_keys,
        "llm_provider": settings.llm_provider,
        "chat_model": settings.chat_model,
        "embedding_model": settings.embedding_model,
        "demo_mode": settings.demo_mode,
    }


# ── Chat ──────────────────────────────────────────────────────────────────────
@app.post("/chat", dependencies=[Depends(require_ai_configured)])
def chat(req: ChatRequest, db: Session = Depends(get_db)):
    """Answer a question from the indexed documents and log it for KPI tracking."""
    demo_rate_limit(req)
    try:
        result = rag_pipeline.ask_question(req.question.strip())
    except Exception as exc:  # surface upstream (LLM / Pinecone) failures cleanly
        raise upstream_error(exc, "AI pipeline") from exc

    convo = Conversation(
        session_id=req.session_id,
        user_question=req.question,
        ai_answer=result["answer"],
        source_documents=json.dumps(result["sources"]),
        response_time_ms=result["response_time_ms"],
        was_answered=result["was_answered"],
    )
    db.add(convo)
    db.commit()
    db.refresh(convo)
    return {**result, "conversation_id": convo.id}


# ── Documents ─────────────────────────────────────────────────────────────────
@app.post("/documents/upload",
          dependencies=[Depends(require_uploads_enabled), Depends(require_ai_configured)])
async def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Upload a PDF / TXT / MD file and index it into the vector store."""
    file_bytes = await file.read()
    if len(file_bytes) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB")

    try:
        chunk_count = await run_in_threadpool(
            document_processor.process_document, file_bytes, file.filename
        )
    except document_processor.UnsupportedFileError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise upstream_error(exc, "Ingestion") from exc

    db.add(Document(filename=file.filename, chunk_count=chunk_count))
    db.commit()
    return {"filename": file.filename, "chunks_created": chunk_count, "status": "success"}


@app.get("/documents")
def list_documents(db: Session = Depends(get_db)):
    docs = db.query(Document).order_by(Document.uploaded_at.desc()).all()
    return [
        {"id": d.id, "filename": d.filename, "chunk_count": d.chunk_count,
         "uploaded_at": d.uploaded_at.isoformat()}
        for d in docs
    ]


# ── Analytics / KPIs ──────────────────────────────────────────────────────────
@app.get("/analytics/kpis")
def get_kpis(db: Session = Depends(get_db)):
    total = db.query(Conversation).count()
    answered = db.query(Conversation).filter(Conversation.was_answered.is_(True)).count()
    avg_time = db.query(func.avg(Conversation.response_time_ms)).scalar() or 0
    avg_rating = db.query(func.avg(Conversation.quality_score)).scalar() or 0
    rated = db.query(Conversation).filter(Conversation.quality_score.isnot(None)).count()
    sessions = db.query(func.count(func.distinct(Conversation.session_id))).scalar() or 0

    cited: set[str] = set()
    for (sources,) in db.query(Conversation.source_documents).all():
        cited.update(json.loads(sources or "[]"))

    return {
        "total_conversations": total,
        "unique_sessions": sessions,
        "resolution_rate": round(answered / total * 100, 1) if total else 0,
        "avg_response_time_ms": round(avg_time),
        "avg_quality_score": round(avg_rating, 2),
        "rated_conversations": rated,
        "documents_indexed": db.query(Document).count(),
        "documents_cited": len(cited),
    }


@app.get("/analytics/trends")
def get_trends(days: int = 14, db: Session = Depends(get_db)):
    """Daily conversation volume and resolution rate for the last N days."""
    days = max(1, min(days, 90))
    since = datetime.now(timezone.utc).date() - timedelta(days=days - 1)
    day = func.date(Conversation.created_at)
    rows = (
        db.query(day, func.count(Conversation.id),
                 func.sum(case((Conversation.was_answered.is_(True), 1), else_=0)))
        .filter(Conversation.created_at >= since)
        .group_by(day)
        .all()
    )
    by_day = {str(r[0]): (r[1], r[2] or 0) for r in rows}
    out = []
    for i in range(days):
        d = str(since + timedelta(days=i))
        total, ans = by_day.get(d, (0, 0))
        out.append({"date": d, "conversations": total,
                    "resolution_rate": round(ans / total * 100, 1) if total else None})
    return out


@app.get("/analytics/top-questions")
def top_questions(limit: int = 10, db: Session = Depends(get_db)):
    """Most frequently asked questions — and the unanswered ones (knowledge gaps)."""
    q = func.lower(func.trim(Conversation.user_question))
    top = db.query(q, func.count()).group_by(q).order_by(func.count().desc()).limit(limit).all()
    gaps = (
        db.query(q, func.count())
        .filter(Conversation.was_answered.is_(False))
        .group_by(q).order_by(func.count().desc()).limit(limit).all()
    )
    return {
        "top_questions": [{"question": t, "count": c} for t, c in top],
        "knowledge_gaps": [{"question": t, "count": c} for t, c in gaps],
    }


@app.get("/analytics/source-usage")
def source_usage(db: Session = Depends(get_db)):
    """How often each document is cited in answers."""
    counts: dict[str, int] = {}
    for (sources,) in db.query(Conversation.source_documents).all():
        for s in json.loads(sources or "[]"):
            counts[s] = counts.get(s, 0) + 1
    return sorted(({"document": k, "citations": v} for k, v in counts.items()),
                  key=lambda r: r["citations"], reverse=True)


@app.post("/analytics/rate")
def rate_conversation(req: RatingRequest, db: Session = Depends(get_db)):
    convo = db.get(Conversation, req.conversation_id)
    if convo is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    convo.quality_score = req.score
    db.commit()
    return {"status": "rated", "conversation_id": convo.id, "score": req.score}
