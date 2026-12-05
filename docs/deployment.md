# Deployment: free public demo

The public demo runs on **Streamlit Community Cloud** as a single app: the Streamlit frontend starts
the FastAPI backend in the same process (`EMBED_BACKEND=true`), so there is one URL, one free host and
no credit card anywhere in the stack.

| Piece | Service | Cost | Notes |
|-------|---------|------|-------|
| App hosting | Streamlit Community Cloud | Free | Deploys from a public GitHub repo; redeploys on every push |
| LLM + embeddings | Google Gemini API (AI Studio key) | Free tier | Keep billing **off** on the Google project, so the worst case is a rate limit, never a bill |
| Vector search | Pinecone Starter | Free | Index is re-seeded automatically on startup |
| KPI database (optional) | Neon Postgres | Free | Without it, SQLite works but analytics reset when the app restarts |
| CI + keep-alive | GitHub Actions | Free | Tests on every push; keeps the Pinecone index active |

## How the demo protects itself
Set by `DEMO_MODE=true`:
- **Read-only knowledge base**: uploads return 403, so visitors cannot add content other visitors see.
- **Rate limits**: 15 questions per chat session per hour and 200 per hour overall, so a single
  visitor cannot exhaust the shared free API quota.

Set by `SEED_SAMPLE_DOCS=true`: on startup the sample policies in `data/sample_docs/` are indexed with
stable IDs (re-indexing overwrites, never duplicates). A fresh container, or a recreated Pinecone index,
always comes up with a working knowledge base and no manual steps.

## Steps
1. **Push the repo to GitHub** as a public repository.
2. Go to https://share.streamlit.io, sign in with GitHub, choose **Create app**, then
   **Deploy a public app from GitHub**.
3. Repository: your repo. Branch: `main`. Main file path: `frontend/app.py`.
   Pick a custom subdomain, e.g. `enterprise-rag-assistant`.
4. Open **Advanced settings**, pick Python **3.12**, and paste these secrets:
   ```toml
   LLM_PROVIDER = "gemini"
   GOOGLE_API_KEY = "your-google-ai-studio-key"
   PINECONE_API_KEY = "your-pinecone-key"
   EMBED_BACKEND = "true"
   DEMO_MODE = "true"
   SEED_SAMPLE_DOCS = "true"
   # Optional, for analytics that survive restarts (free Neon project, "Connection string"):
   # DATABASE_URL = "postgresql://user:password@ep-xxxx.neon.tech/neondb?sslmode=require"
   ```
5. Click **Deploy**. The first build takes a few minutes.
6. In the GitHub repo, go to **Settings > Secrets and variables > Actions** and add `PINECONE_API_KEY`,
   so the keep-alive workflow can run.
7. Put the app URL at the top of the README and on your CV and LinkedIn.

## Things to know
- **Sleeping**: Community Cloud puts apps to sleep after 12 hours without visitors. The next visitor
  sees a "wake up" button and the app is back in under a minute. The README screenshots show the app
  even while it sleeps.
- **Pinecone inactivity**: free indexes that get no API calls for several days can be archived. The
  `keepalive` workflow reads the index every 3 days. GitHub pauses scheduled workflows in repos with
  no commits for 60 days; re-enable it from the Actions tab if that happens.
- **Secrets** live only in the Streamlit secrets box and GitHub Actions secrets, never in the repo.

## Other options
- **Docker anywhere**: `docker compose up --build` runs backend and frontend as separate containers.
- **AWS EC2**: the same compose file on an Ubuntu instance (allow inbound 8501). Free only during the
  12-month AWS free tier, so it is not used for the permanent demo.
