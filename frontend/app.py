"""Page 1 — Chat interface. Answers come only from uploaded documents, with citations."""
import uuid

import streamlit as st

from utils import APIError, api_post, backend_status_sidebar

st.set_page_config(page_title="Enterprise AI Chatbot Platform", page_icon="🤖", layout="wide")

st.title("🤖 Enterprise AI Chatbot Platform")
health = backend_status_sidebar()
model = health["chat_model"] if health else "an LLM"
st.caption(f"Ask questions about your company documents. Powered by RAG + {model}.")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

with st.sidebar:
    if st.button("🗑️ New conversation", use_container_width=True):
        st.session_state.messages = []
        st.session_state.session_id = str(uuid.uuid4())
        st.rerun()


def submit_rating(convo_id: int, key: str) -> None:
    stars = st.session_state.get(key)
    if stars is None:
        return
    try:
        api_post("/analytics/rate", json={"conversation_id": convo_id, "score": stars + 1})
        st.toast("Thanks for the feedback!", icon="⭐")
    except APIError as exc:
        st.toast(f"Rating failed: {exc}", icon="⚠️")


def render_assistant_extras(msg: dict) -> None:
    if msg.get("sources"):
        st.caption(f"📄 Sources: {', '.join(msg['sources'])}")
    if msg.get("response_time_ms") is not None:
        st.caption(f"⏱️ {msg['response_time_ms'] / 1000:.1f}s")
    if msg.get("conversation_id"):
        key = f"rating_{msg['conversation_id']}"
        st.feedback("stars", key=key, on_change=submit_rating, args=(msg["conversation_id"], key))


# Chat history (re-rendered every run, so ratings remain available on every answer)
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            render_assistant_extras(msg)

prompt = st.chat_input("Ask a question about your documents...")

if not st.session_state.messages and not prompt:
    st.info("Upload documents on the **Documents** page, then ask a question below.", icon="💡")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Searching documents and generating answer..."):
            try:
                data = api_post("/chat", json={
                    "question": prompt, "session_id": st.session_state.session_id})
                msg = {
                    "role": "assistant",
                    "content": data["answer"],
                    "sources": data.get("sources", []),
                    "response_time_ms": data.get("response_time_ms"),
                    "conversation_id": data.get("conversation_id"),
                }
            except APIError as exc:
                msg = {"role": "assistant", "content": f"⚠️ {exc}"}
        st.markdown(msg["content"])
        render_assistant_extras(msg)
    st.session_state.messages.append(msg)
