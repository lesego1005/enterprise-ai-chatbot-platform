"""Shared helpers for the Streamlit frontend: API client, embedded backend, theme."""
import html
import os
import sys
import threading
import time
from pathlib import Path

import requests
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent / "assets"


def _secrets_to_env() -> None:
    """Hosted Streamlit keeps configuration in st.secrets; the backend reads environment variables."""
    try:
        items = dict(st.secrets)
    except Exception:  # no secrets.toml locally: .env is used instead
        return
    for key, value in items.items():
        if isinstance(value, (str, int, float, bool)):
            os.environ.setdefault(key.upper(), str(value))


_secrets_to_env()

# EMBED_BACKEND=true runs the FastAPI backend inside this process (single-container hosting such
# as Streamlit Community Cloud). Otherwise the frontend talks to a separately running backend.
EMBED_BACKEND = os.getenv("EMBED_BACKEND", "").lower() in {"1", "true", "yes"}
EMBED_PORT = int(os.getenv("EMBED_PORT", "8000"))
# In Docker the backend is reachable as http://backend:8000 (set via API_URL in docker-compose).
# 127.0.0.1 rather than "localhost": on Windows "localhost" tries IPv6 first and adds ~2s per call.
API_URL = (f"http://127.0.0.1:{EMBED_PORT}" if EMBED_BACKEND
           else os.getenv("API_URL", "http://127.0.0.1:8000")).rstrip("/")
TIMEOUT = 120


class APIError(Exception):
    pass


def _handle(resp: requests.Response):
    if resp.ok:
        return resp.json()
    try:
        detail = resp.json().get("detail", resp.text)
    except ValueError:
        detail = resp.text
    raise APIError(detail if resp.status_code in (403, 429) else f"{resp.status_code}: {detail}")


def api_get(path: str, **params):
    try:
        return _handle(requests.get(f"{API_URL}{path}", params=params, timeout=TIMEOUT))
    except requests.ConnectionError as exc:
        raise APIError(f"Cannot reach the backend at {API_URL}. Is it running?") from exc


def api_post(path: str, json=None, files=None):
    try:
        return _handle(requests.post(f"{API_URL}{path}", json=json, files=files, timeout=TIMEOUT))
    except requests.ConnectionError as exc:
        raise APIError(f"Cannot reach the backend at {API_URL}. Is it running?") from exc


@st.cache_resource
def _embedded_backend() -> dict:
    """Start uvicorn in a daemon thread once per process; record why it stopped, if it does."""
    import traceback

    import uvicorn

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)  # relative paths (SQLite file, sample docs) resolve from the project root
    state: dict = {"error": None}

    def run() -> None:
        try:
            uvicorn.Server(uvicorn.Config(
                "backend.main:app", host="127.0.0.1", port=EMBED_PORT, log_level="warning")).run()
            state["error"] = "The backend server stopped."
        except BaseException:  # uvicorn exits via SystemExit when the app fails to import
            state["error"] = traceback.format_exc()
            print(state["error"], file=sys.stderr, flush=True)

    state["thread"] = threading.Thread(target=run, daemon=True, name="embedded-backend")
    state["thread"].start()
    return state


def start_embedded_backend(timeout_s: float = 90) -> str | None:
    """Ensure the in-process backend is answering. Returns an error message, or None when ready.

    Not cached: a slow first start (cold container) is waited for again on the next rerun
    instead of being remembered as a failure.
    """
    state = _embedded_backend()
    deadline = time.monotonic() + timeout_s
    with st.spinner("Starting the assistant..."):
        while time.monotonic() < deadline:
            try:
                if requests.get(f"{API_URL}/health", timeout=1).ok:
                    return None
            except requests.RequestException:
                pass
            if not state["thread"].is_alive():
                return state["error"] or "The backend thread exited."
            time.sleep(0.5)
    return f"The backend did not answer within {timeout_s:.0f} seconds."


def get_health() -> dict | None:
    try:
        return api_get("/health")
    except APIError:
        return None


# ── Theme ─────────────────────────────────────────────────────────────────────
_CSS = """
<style>
#MainMenu, footer, [data-testid="stDeployButton"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"] { display: none !important; }
header[data-testid="stHeader"] { background: transparent; }
[data-testid="stMainBlockContainer"] { padding-top: 2.5rem; max-width: 1180px; }

h1, h2, h3 { letter-spacing: -0.02em; }
.page-header h1 { font-size: 1.75rem; font-weight: 600; margin: 0 0 .25rem 0; padding: 0; }
.page-header p { color: #6B6B6B; margin: 0 0 1.25rem 0; font-size: .95rem; }
.muted { color: #6B6B6B; font-size: .85rem; }

/* Sidebar */
[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] { border-radius: .6rem; }
.status { display: flex; align-items: center; gap: .5rem; font-size: .8rem; color: #6B6B6B;
          padding: .25rem .1rem; }
.status .dot { width: .5rem; height: .5rem; border-radius: 50%; background: #16A34A; flex: none; }
.status .dot.off { background: #DC2626; }
.status .dot.warn { background: #D97706; }

/* Cards: metrics and bordered containers */
[data-testid="stMetric"] { background: #FFFFFF; border: 1px solid #E6E4DF; border-radius: 14px;
                           padding: 1rem 1.1rem; }
[data-testid="stMetricLabel"] p { color: #6B6B6B; font-size: .8rem; font-weight: 500; }
[data-testid="stMetricValue"] { font-size: 1.6rem; font-weight: 600; }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }

/* Buttons */
.stButton button { border-radius: .7rem; font-weight: 500; }
</style>
"""

_CHAT_CSS = """
<style>
[data-testid="stMainBlockContainer"] { max-width: 780px; padding-bottom: 7rem; }

/* Messages: no avatars; user turns as a soft right-aligned bubble, assistant turns as plain text */
[data-testid="stChatMessage"] { background: transparent; padding: .35rem 0; gap: 0; }
[data-testid^="stChatMessageAvatar"] { display: none; }
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    justify-content: flex-end; }
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"])
  [data-testid="stChatMessageContent"] {
    background: #F1F0ED; border-radius: 1.25rem; padding: .65rem 1.05rem;
    flex: 0 1 auto; max-width: 85%; margin: 0 0 0 auto; }
[data-testid="stChatMessageContent"] p { line-height: 1.65; }

/* Composer */
[data-testid="stChatInput"] { border-radius: 1.5rem; box-shadow: 0 2px 12px rgba(0,0,0,.06); }
[data-testid="stBottomBlockContainer"] { max-width: 780px; padding-bottom: 1.5rem; }

/* Empty state */
.hero { text-align: center; margin: 14vh 0 2rem 0; }
.hero h1 { font-size: 2rem; font-weight: 600; letter-spacing: -0.03em; margin-bottom: .4rem; }
.hero p { color: #6B6B6B; max-width: 520px; margin: 0 auto; }
[class*="st-key-suggest_"] button { text-align: left; justify-content: flex-start; height: auto; min-height: 3.4rem;
                  padding: .7rem 1rem; background: #FFFFFF; border: 1px solid #E6E4DF;
                  color: #3A3A3A; }
[class*="st-key-suggest_"] button > div { justify-content: flex-start; width: 100%; }
[class*="st-key-suggest_"] button p { white-space: normal; text-align: left; }
[class*="st-key-suggest_"] button:hover { background: #F8F7F4; border-color: #D6D3CC; color: #1A1A1A; }

/* Answer footer: source chips + timing */
.meta { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem; margin-top: .25rem; }
.chip { display: inline-flex; align-items: center; gap: .3rem; font-size: .75rem;
        color: #3A3A3A; background: #F4F4F2; border: 1px solid #E6E4DF;
        border-radius: 999px; padding: .15rem .6rem; }
.chip svg { width: 12px; height: 12px; }
.meta .time { font-size: .75rem; color: #8A8A8A; margin-left: .25rem; }
</style>
"""

_DOC_ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">'
             '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
             '<path d="M14 2v6h6"/></svg>')


def apply_theme() -> None:
    st.html(_CSS)


def apply_chat_theme() -> None:
    st.html(_CHAT_CSS)


def page_header(title: str, subtitle: str = "") -> None:
    sub = f"<p>{html.escape(subtitle)}</p>" if subtitle else ""
    st.html(f'<div class="page-header"><h1>{html.escape(title)}</h1>{sub}</div>')


def answer_meta(sources: list[str], response_time_ms: float | None) -> None:
    chips = "".join(f'<span class="chip">{_DOC_ICON}{html.escape(s)}</span>' for s in sources)
    timing = (f'<span class="time">{response_time_ms / 1000:.1f}s</span>'
              if response_time_ms is not None else "")
    if chips or timing:
        st.html(f'<div class="meta">{chips}{timing}</div>')


def sidebar_status(health: dict | None) -> None:
    if health is None:
        dot, text = "off", ("Backend offline" if EMBED_BACKEND
                            else "Backend offline (set EMBED_BACKEND for single-app hosting)")
    elif not health.get("ai_configured"):
        dot, text = "warn", "Missing " + ", ".join(health.get("missing_keys", []))
    else:
        dot, text = "", f"Online · {health.get('chat_model', '')}"
    st.html(f'<div class="status"><span class="dot {dot}"></span>{html.escape(text)}</div>')
