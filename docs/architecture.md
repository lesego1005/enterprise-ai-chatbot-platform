# Architecture

```
                ┌──────────────────────────── Streamlit frontend (:8501) ───────────────────────────┐
                │  Chat (views/chat.py)  Knowledge base (views/documents.py)  Analytics (analytics)  │
                └──────────┬───────────────────────┬────────────────────────────┬───────────────────┘
                           │ POST /chat            │ POST /documents/upload     │ GET /analytics/*
                           ▼                       ▼                            ▼
                ┌──────────────────────────── FastAPI backend (:8000) ──────────────────────────────┐
                │  rag_pipeline.py            document_processor.py           database.py (SQLite)  │
                └──────┬──────────────┬─────────────┬───────────────┬──────────────────┬────────────┘
                       │ retrieve k=4 │ generate    │ embed chunks  │ upsert vectors   │ audit log + KPIs
                       ▼              ▼             ▼               ▼                  ▼
                   Pinecone      Chat LLM            Embedding model                chatbot.db
                                  (Gemini Flash / GPT-4o-mini, selected by LLM_PROVIDER)
```

## Ingestion flow (document_processor.py)
1. User uploads PDF / TXT / MD on the Knowledge base page.
2. Text is extracted per page (`pypdf`); empty/scanned files are rejected with a clear error.
3. `RecursiveCharacterTextSplitter` splits text into 500-character chunks with 50-character overlap.
4. Each chunk is tagged with `source_file` and `page` metadata.
5. Chunks are embedded (`gemini-embedding-001`, 768 dims, or `text-embedding-3-small`, 1536 dims) and upserted into a Pinecone
   serverless index (created automatically on first use, cosine metric).
6. The file is registered in the `documents` table.

## Question-answering flow (rag_pipeline.py)
1. The question is embedded and the top-k (4) most similar chunks are retrieved from Pinecone.
2. Chunks are formatted into a context block labelled `[file, page N]`.
3. A LangChain LCEL chain (`prompt | llm | parser`) sends the system prompt + context + question to the configured chat model.
4. If the answer is the prescribed fallback, or nothing was retrieved, the conversation is marked
   `was_answered = false` and no sources are shown.
5. The backend logs the conversation with latency for KPI tracking and returns a `conversation_id`
   used for the star rating.

## Provider abstraction (llm_providers.py)
`LLM_PROVIDER` in `.env` selects `gemini` (default, free tier) or `openai`. `llm_providers.py` returns the
matching LangChain chat model and embeddings; nothing else in the pipeline knows which vendor is in use.

| Setting | gemini | openai |
|---------|--------|--------|
| Chat model | `gemini-flash-lite-latest` | `gpt-4o-mini` |
| Embeddings | `gemini-embedding-001` (768-d) | `text-embedding-3-small` (1536-d) |
| Pinecone index | `enterprise-chatbot-gemini` | `enterprise-chatbot-openai` |
| Key | `GOOGLE_API_KEY` | `OPENAI_API_KEY` |

Each provider uses its own Pinecone index because vectors from different embedding models are not
comparable; the app refuses to start ingestion against an index with the wrong dimension. After switching
provider, re-upload documents. Free-tier rate-limit errors are returned as HTTP 429 with a clear message.

## Safety controls
| Control | Implementation |
|---------|---------------|
| Grounding | System prompt restricts the model to retrieved context only |
| Deterministic fallback | Fixed "could not find" message, detected for KPI tracking |
| Citations | Sources derived from retrieval metadata, shown only for grounded answers |
| Prompt-injection hardening | System prompt tells the model to ignore instructions inside documents |
| Low temperature | 0.1 on OpenAI; Gemini keeps Google's recommended default |
| Latency-aware model choice | Gemini Flash-Lite: same answer accuracy as full Flash in testing, ~10x faster on the free tier |
| Audit log | Every question/answer stored with timestamp, sources and latency |
| Secrets | API keys only in `.env` (git-ignored, docker-ignored) |
| Input limits | Question length ≤ 2000 chars, upload size ≤ 20 MB, file-type allow-list |
| Public demo mode | Read-only knowledge base, per-session and global hourly question limits |
| Idempotent ingestion | Stable chunk IDs per file: re-indexing overwrites instead of duplicating |

## Deployment
- **Local:** two processes (`uvicorn` + `streamlit`).
- **Public demo:** one Streamlit Community Cloud app with `EMBED_BACKEND=true` (the backend runs in a
  background thread of the same process). See [deployment.md](deployment.md).
- **Docker:** `docker compose up --build` — backend + frontend containers; frontend reaches the backend at
  `http://backend:8000`; SQLite persisted in a named volume.
- **AWS EC2:** see [deployment.md](deployment.md).
