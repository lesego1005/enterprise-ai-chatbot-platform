"""Persistence (SQLite locally, optional hosted Postgres): conversation audit log + document registry (powers the KPI dashboard)."""
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.config import settings

Base = declarative_base()
_url = settings.sqlalchemy_url
engine = create_engine(
    _url,
    connect_args={"check_same_thread": False} if _url.startswith("sqlite") else {},
    pool_pre_ping=True,  # serverless Postgres drops idle connections
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, index=True)
    user_question = Column(Text)
    ai_answer = Column(Text)
    source_documents = Column(Text)          # JSON list of source file names
    response_time_ms = Column(Float)
    was_answered = Column(Boolean)           # False when the AI could not find the answer
    quality_score = Column(Float, nullable=True)  # Optional user rating 1-5
    created_at = Column(DateTime, default=_utcnow, index=True)


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, index=True)
    chunk_count = Column(Integer)
    uploaded_at = Column(DateTime, default=_utcnow)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
