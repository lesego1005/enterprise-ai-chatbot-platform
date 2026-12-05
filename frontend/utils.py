"""Shared helpers for the Streamlit frontend."""
import os

import requests
import streamlit as st

# In Docker the backend is reachable as http://backend:8000 (set via API_URL in docker-compose).
# 127.0.0.1 rather than "localhost": on Windows "localhost" tries IPv6 first and adds ~2s per call.
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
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
    raise APIError(f"{resp.status_code}: {detail}")


def api_get(path: str, **params):
    try:
        return _handle(requests.get(f"{API_URL}{path}", params=params, timeout=TIMEOUT))
    except requests.ConnectionError as exc:
        raise APIError(f"Cannot reach backend at {API_URL}. Is it running?") from exc


def api_post(path: str, json=None, files=None):
    try:
        return _handle(requests.post(f"{API_URL}{path}", json=json, files=files, timeout=TIMEOUT))
    except requests.ConnectionError as exc:
        raise APIError(f"Cannot reach backend at {API_URL}. Is it running?") from exc


def backend_status_sidebar() -> dict | None:
    """Show backend / AI configuration status in the sidebar; returns the /health payload."""
    with st.sidebar:
        try:
            health = api_get("/health")
        except APIError as exc:
            st.error(str(exc), icon="🚫")
            st.caption("Start it with: `uvicorn backend.main:app --reload`")
            return None
        st.success("Backend online", icon="✅")
        st.caption(f"🧠 {health.get('llm_provider', '?')} · {health.get('chat_model', '?')}")
        if not health.get("ai_configured"):
            keys = " and ".join(health.get("missing_keys", [])) or "API keys"
            st.warning(f"Missing in .env: {keys}", icon="⚠️")
        return health
