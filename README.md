# Enterprise AI Chatbot Platform

![Python](https://img.shields.io/badge/python-3.11+-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-frontend-FF4B4B?logo=streamlit&logoColor=white)
![Docker](https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)
[![tests](https://github.com/lesego1005/lesego1005-enterprise-ai-chatbot-platform/actions/workflows/tests.yml/badge.svg)](https://github.com/lesego1005/lesego1005-enterprise-ai-chatbot-platform/actions/workflows/tests.yml)

**Live demo: [lesego-rag-assistant.streamlit.app](https://lesego-rag-assistant.streamlit.app)** (if it is asleep, click "wake up" and give it under a minute)

**An end-to-end retrieval-augmented generation (RAG) chatbot with outcome KPIs, built around the enterprise "expert chatbot" use case: employees ask questions and get answers grounded in company documents.**

Business users upload company documents; an AI assistant answers questions **only** from those documents, with citations,
a fixed "I could not find this" fallback, a full audit log and a live analytics dashboard. The demo uses three
fictional sample policies (leave, IT security, travel expenses).

---

## Screenshots
![Home](docs/screenshots/home.jpg)

**Chat**: grounded answers with citations, and an honest fallback when the documents don't cover the question:

![Chat interface](docs/screenshots/chat.jpg)

**Analytics**: adoption, resolution rate vs. target, latency, quality, trends and knowledge gaps:

![KPI dashboard](docs/screenshots/kpi_dashboard.jpg)
![Trends and knowledge gaps](docs/screenshots/kpi_trends_gaps.jpg)

## Features
- **RAG pipeline** — LangChain + embeddings + Pinecone vector search; the LLM answers only from retrieved context
- **Provider-agnostic** — switch between Google Gemini (free tier) and OpenAI with one line in `.env` (`LLM_PROVIDER`); no vendor lock-in
- **Citation-backed answers** — every grounded answer shows its source documents
- **Hallucination guardrails** — grounding system prompt, fixed fallback answer, prompt-injection hardening, sources taken from retrieval metadata
- **Document management** — upload PDF / TXT / Markdown through the UI; automatic chunking and indexing
- **Analytics**: adoption, resolution rate, latency, quality score, daily trends, knowledge gaps, citation coverage
- **User quality feedback** — 1–5 star rating on every answer
- **Audit logging** — every conversation stored with sources, latency and outcome (SQLite locally, Postgres optional)
- **Modern chat UI**: clean, ChatGPT-style layout with suggested questions, source chips and per-answer timing
- **Free public demo**: single-app deployment on Streamlit Community Cloud, read-only demo mode, per-session rate limits and a self-seeding knowledge base ([docs/deployment.md](docs/deployment.md))
- **Docker**: backend + frontend as two containers with one command; the image is built in CI
- **CI**: GitHub Actions runs the tests and builds the Docker image on every push
- **Product backlog** — epics with outcome KPIs, priorities and kill criteria ([docs/product_backlog.md](docs/product_backlog.md))
- **Tested** — 28 pytest tests covering the RAG logic, every API endpoint, demo-mode limits and provider switching, with no network calls

## Architecture
```
 Streamlit UI (:8501)  ── Chat · Knowledge base · Analytics
        │  REST (separate process locally; same process in the hosted demo)
        ▼
 FastAPI (:8000) ──► RAG pipeline ──► Pinecone (vector search)
        │                  └────────► LLM + embeddings: Gemini (default, free) or OpenAI
        └──► SQLite or Postgres (audit log + KPIs)
```
Full details: [docs/architecture.md](docs/architecture.md)

## Tech Stack
| Component | Technology | Purpose |
|-----------|-----------|---------|
| Frontend | Streamlit + Plotly | Chat UI, document upload, analytics dashboard |
| Backend | FastAPI + Uvicorn | REST API, request validation, orchestration |
| LLM | Google Gemini Flash-Lite (default, free tier) · OpenAI GPT-4o-mini (optional) | Answer generation |
| Embeddings | gemini-embedding-001 (768-d) · text-embedding-3-small (1536-d) | Semantic vectors |
| RAG framework | LangChain (LCEL) | Prompting, chunking, retrieval |
| Vector DB | Pinecone (serverless, AWS us-east-1) | Similarity search |
| Database | SQLite or Postgres (Neon) via SQLAlchemy | Conversation audit log, KPI data |
| Packaging | Docker + Docker Compose | Reproducible deployment |
| Hosting | Streamlit Community Cloud, GitHub Actions | Free public demo, CI |

## Quick Start
Prerequisites: Python 3.11+ (3.12 recommended) and two **free** keys — a [Google AI Studio API key](https://aistudio.google.com/apikey) (Gemini) and a [Pinecone API key](https://app.pinecone.io) (Starter plan).
To use OpenAI instead, set `LLM_PROVIDER=openai` and `OPENAI_API_KEY` in `.env` (paid, pre-purchased credits).

```bash
git clone https://github.com/lesego1005/lesego1005-enterprise-ai-chatbot-platform
cd lesego1005-enterprise-ai-chatbot-platform
python -m venv .venv
.venv\Scripts\activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env  — then add your keys
uvicorn backend.main:app --reload --port 8000     # terminal 1
streamlit run frontend/app.py                     # terminal 2
```
Open http://localhost:8501, go to **Knowledge base**, upload the samples from `data/sample_docs/` (or set
`SEED_SAMPLE_DOCS=true` in `.env` to index them automatically on startup), and ask
*"How many days of annual leave do I get?"*. API docs: http://localhost:8000/docs

### With Docker
```bash
docker compose up --build
```
Frontend: http://localhost:8501 · Backend: http://localhost:8000/docs

### Run tests
```bash
pytest
```

## KPI Framework
| KPI | Definition | Target | Business Value |
|-----|-----------|--------|----------------|
| Adoption | Total conversations per day | > 50 / day | Measures user uptake |
| Resolution Rate | % questions answered from docs | > 85% | Measures knowledge coverage |
| Response Time | Milliseconds to generate an answer | < 3000 ms | Measures user experience |
| Quality Score | Average user star rating | > 4.0 / 5 | Measures answer accuracy |
| Document Coverage | Unique docs referenced in answers | Growing | Measures knowledge-base health |

Methodology: [docs/kpi_framework.md](docs/kpi_framework.md)

## Business Case — Why This Is Enterprise-Safe
- **Grounded by design** — the model is instructed to use only retrieved document context and to say so when the answer isn't there, which keeps hallucinations rare and visible as a KPI.
- **Auditability** — every question, answer, source and latency is logged for compliance review.
- **Controllable behaviour** — the system prompt is a single, version-controlled configuration point.
- **Measurable value** — outcome KPIs prove (or disprove) business value; knowledge gaps show where to invest next.
- **Product discipline** — features enter the backlog only with an outcome KPI; low-value epics are parked or killed.

## API
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health, configured provider and model, demo mode |
| POST | `/chat` | Ask a question → answer, sources, latency, conversation_id (rate-limited in demo mode) |
| POST | `/documents/upload` | Upload & index a PDF / TXT / MD file (disabled in demo mode) |
| GET | `/documents` | List indexed documents |
| GET | `/analytics/kpis` | Headline KPIs |
| GET | `/analytics/trends` | Daily volume and resolution rate |
| GET | `/analytics/top-questions` | Top questions and knowledge gaps |
| GET | `/analytics/source-usage` | Citations per document |
| POST | `/analytics/rate` | Rate an answer 1–5 |

## Deployment
The public demo is free and needs no credit card: one Streamlit Community Cloud app that runs the
FastAPI backend in-process, Gemini's free tier, Pinecone Starter, and optionally Neon Postgres for
persistent analytics. In demo mode the knowledge base is read-only, questions are rate-limited, and the
sample documents are re-indexed automatically on startup.

Step-by-step guide, plus Docker and AWS EC2 options: [docs/deployment.md](docs/deployment.md)

## Project Structure
```
backend/      FastAPI app, RAG pipeline, ingestion, database, config
frontend/     Streamlit app: app.py (navigation, theme), views/ (chat, knowledge base, analytics)
data/         Fictional sample policies used by the demo
tests/        pytest suite (RAG logic, API, providers, demo mode)
docs/         Architecture, deployment, product backlog, KPI framework
.github/      CI (tests) and the demo keep-alive workflow
```

## Lessons Learned
- **RAG quality is mostly retrieval quality** — chunk size, overlap and top-k matter more than the LLM choice.
- **Prompt engineering is a control surface** — a fixed fallback sentence makes "unanswered" measurable, turning a prompt into a KPI.
- **Cite from metadata, not from the model** — sources come from retrieval metadata, so citations can't be hallucinated.
- **Measure from day one** — logging every interaction made the KPI dashboard almost free to build.
- **Model choice is a latency decision** — on the Gemini free tier the full Flash "thinking" model took 15–60 s per answer; Flash-Lite gave identical answers on my test set in ~3–6 s. Grounded extraction doesn't need heavy reasoning, and the KPI dashboard made the problem visible immediately.
- **Abstract the model provider** — a small factory layer made swapping OpenAI for Gemini a config change, not a rewrite; each provider gets its own vector index because embeddings from different models aren't comparable.
- **A public demo is a product, not a port-forward**: read-only mode, rate limits and self-seeding make a free-tier deployment safe to share and able to recover on its own after a restart.

## License
MIT, see [LICENSE](LICENSE)
