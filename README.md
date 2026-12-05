# 🤖 Enterprise AI Chatbot Platform

![Python](https://img.shields.io/badge/python-3.11+-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-frontend-FF4B4B?logo=streamlit&logoColor=white)
![Docker](https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)

**A production-grade RAG chatbot platform demonstrating enterprise AI engineering — built to mirror the BMW Expert Chatbot architecture.**

Business users upload company documents; an AI assistant answers questions **only** from those documents, with citations,
a deterministic "I don't know" fallback, a full audit log and a live outcome-KPI dashboard.

---

## 📸 Screenshots
**Chat** — grounded answers with citations, and an honest fallback when the documents don't cover the question:

![Chat interface](docs/screenshots/chat.jpg)

**Outcome KPI dashboard** — adoption, resolution rate vs. target, latency, quality, trends and knowledge gaps:

![KPI dashboard](docs/screenshots/kpi_dashboard.jpg)
![Trends and knowledge gaps](docs/screenshots/kpi_trends_gaps.jpg)

## ✨ Features
- **RAG pipeline** — LangChain + embeddings + Pinecone vector search; the LLM answers only from retrieved context
- **Provider-agnostic** — switch between Google Gemini (free tier) and OpenAI with one line in `.env` (`LLM_PROVIDER`); no vendor lock-in
- **Citation-backed answers** — every grounded answer shows its source documents
- **Hallucination guardrails** — engineered system prompt, fixed fallback answer, prompt-injection hardening, temperature 0.1
- **Document management** — upload PDF / TXT / Markdown through the UI; automatic chunking and indexing
- **Outcome KPI dashboard** — adoption, resolution rate, latency, quality score, daily trends, knowledge gaps, citation coverage
- **User quality feedback** — 1–5 star rating on every answer
- **Audit logging** — every conversation stored in SQLite with sources, latency and outcome
- **Docker** — backend + frontend run with one command; cloud-ready for AWS EC2
- **Product backlog** — epics with outcome KPIs, priorities and kill criteria ([docs/product_backlog.md](docs/product_backlog.md))
- **Tested** — 25 pytest tests covering the RAG logic and every API endpoint, with no network calls

## 🏗️ Architecture
```
 Streamlit UI (:8501)  ── Chat · Documents · KPI Dashboard
        │  REST
        ▼
 FastAPI (:8000) ──► RAG pipeline ──► Pinecone (vector search)
        │                  └────────► LLM + embeddings: Gemini (default, free) or OpenAI
        └──► SQLite (audit log + KPIs)
```
Full details: [docs/architecture.md](docs/architecture.md)

## 🧰 Tech Stack
| Component | Technology | Purpose |
|-----------|-----------|---------|
| Frontend | Streamlit + Plotly | Chat UI, document upload, KPI dashboard |
| Backend | FastAPI + Uvicorn | REST API, request validation, orchestration |
| LLM | Google Gemini Flash (default) · OpenAI GPT-4o-mini (optional) | Answer generation |
| Embeddings | gemini-embedding-001 (768-d) · text-embedding-3-small (1536-d) | Semantic vectors |
| RAG framework | LangChain (LCEL) | Prompting, chunking, retrieval |
| Vector DB | Pinecone (serverless, AWS us-east-1) | Similarity search |
| Database | SQLite + SQLAlchemy | Conversation audit log, KPI data |
| Packaging | Docker + Docker Compose | Reproducible deployment |
| Cloud | AWS EC2 | Hosting |

## 🚀 Quick Start
Prerequisites: Python 3.11+ and two **free** keys — a [Google AI Studio API key](https://aistudio.google.com/apikey) (Gemini) and a [Pinecone API key](https://app.pinecone.io) (Starter plan).
To use OpenAI instead, set `LLM_PROVIDER=openai` and `OPENAI_API_KEY` in `.env` (paid, pre-purchased credits).

```bash
git clone https://github.com/YOUR-USERNAME/enterprise-ai-chatbot-platform
cd enterprise-ai-chatbot-platform
python -m venv .venv
.venv\Scripts\activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env  — then add your keys
uvicorn backend.main:app --reload --port 8000     # terminal 1
streamlit run frontend/app.py                     # terminal 2
```
Open http://localhost:8501, go to **Documents**, upload the samples from `data/sample_docs/`, and ask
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

## 📊 KPI Framework
| KPI | Definition | Target | Business Value |
|-----|-----------|--------|----------------|
| Adoption | Total conversations per day | > 50 / day | Measures user uptake |
| Resolution Rate | % questions answered from docs | > 85% | Measures knowledge coverage |
| Response Time | Milliseconds to generate an answer | < 3000 ms | Measures user experience |
| Quality Score | Average user star rating | > 4.0 / 5 | Measures answer accuracy |
| Document Coverage | Unique docs referenced in answers | Growing | Measures knowledge-base health |

Methodology: [docs/kpi_framework.md](docs/kpi_framework.md)

## 💼 Business Case — Why This Is Enterprise-Safe
- **No hallucinations by design** — the model may only use retrieved document context; if the answer isn't there it says so.
- **Auditability** — every question, answer, source and latency is logged for compliance review.
- **Controllable behaviour** — the system prompt is a single, version-controlled configuration point.
- **Measurable value** — outcome KPIs prove (or disprove) business value; knowledge gaps show where to invest next.
- **Product discipline** — features enter the backlog only with an outcome KPI; low-value epics are parked or killed.

## 🔌 API
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health + whether API keys are configured |
| POST | `/chat` | Ask a question → answer, sources, latency, conversation_id |
| POST | `/documents/upload` | Upload & index a PDF / TXT / MD file |
| GET | `/documents` | List indexed documents |
| GET | `/analytics/kpis` | Headline KPIs |
| GET | `/analytics/trends` | Daily volume and resolution rate |
| GET | `/analytics/top-questions` | Top questions and knowledge gaps |
| GET | `/analytics/source-usage` | Citations per document |
| POST | `/analytics/rate` | Rate an answer 1–5 |

## ☁️ Deploying to AWS EC2 (free tier)
1. Launch an **Ubuntu 24.04 t2.micro / t3.micro** instance; in the security group allow inbound TCP **22** (your IP) and **8501** (and **8000** if you want the API docs public).
2. SSH in and install Docker:
   ```bash
   sudo apt update && sudo apt install -y docker.io docker-compose-v2 git
   sudo usermod -aG docker $USER && newgrp docker
   ```
3. Clone the repo, create `.env` with your keys, and start:
   ```bash
   git clone https://github.com/YOUR-USERNAME/enterprise-ai-chatbot-platform && cd enterprise-ai-chatbot-platform
   nano .env
   docker compose up -d --build
   ```
4. Open `http://<EC2-public-IP>:8501`.

> The demo has no authentication — restrict the security group to known IPs, or put it behind a login, before sharing widely.

## 📁 Project Structure
```
backend/      FastAPI app, RAG pipeline, ingestion, database, config
frontend/     Streamlit chat app + Documents and KPI Dashboard pages
data/         Sample documents for testing
tests/        pytest suite (RAG logic + API)
docs/         Architecture, product backlog, KPI framework
```

## 🎓 Lessons Learned
- **RAG quality is mostly retrieval quality** — chunk size, overlap and top-k matter more than the LLM choice.
- **Prompt engineering is a control surface** — a fixed fallback sentence makes "unanswered" measurable, turning a prompt into a KPI.
- **Cite from metadata, not from the model** — sources come from retrieval metadata, so citations can't be hallucinated.
- **Measure from day one** — logging every interaction made the KPI dashboard almost free to build.
- **Model choice is a latency decision** — on the Gemini free tier the full Flash "thinking" model took 15–60 s per answer; Flash-Lite gave identical answers on my test set in ~3–6 s. Grounded extraction doesn't need heavy reasoning, and the KPI dashboard made the problem visible immediately.
- **Abstract the model provider** — a small factory layer made swapping OpenAI for Gemini a config change, not a rewrite; each provider gets its own vector index because embeddings from different models aren't comparable.
- **Containers remove "works on my machine"** — the same image runs locally and on EC2.

## 📄 License
MIT
