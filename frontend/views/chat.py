"""Chat: answers come only from the indexed documents, with source citations."""
import streamlit as st

from utils import APIError, answer_meta, api_post, apply_chat_theme

apply_chat_theme()

SUGGESTIONS = [
    "How many leave days do I get?",
    "What are the password requirements?",
    "What is the hotel limit abroad?",
    "What do I do with a phishing email?",
]


def submit_rating(convo_id: int, key: str) -> None:
    stars = st.session_state.get(key)
    if stars is None:
        return
    try:
        api_post("/analytics/rate", json={"conversation_id": convo_id, "score": stars + 1})
        st.toast("Thanks for the feedback", icon=":material/check_circle:")
    except APIError as exc:
        st.toast(f"Rating failed: {exc}", icon=":material/error:")


def render_assistant_extras(msg: dict) -> None:
    answer_meta(msg.get("sources", []), msg.get("response_time_ms"))
    if msg.get("conversation_id"):
        key = f"rating_{msg['conversation_id']}"
        st.feedback("stars", key=key, on_change=submit_rating, args=(msg["conversation_id"], key))


def ask(question: str) -> dict:
    try:
        data = api_post("/chat", json={"question": question,
                                       "session_id": st.session_state.session_id})
        return {"role": "assistant", "content": data["answer"],
                "sources": data.get("sources", []),
                "response_time_ms": data.get("response_time_ms"),
                "conversation_id": data.get("conversation_id")}
    except APIError as exc:
        return {"role": "assistant", "content": f"**Something went wrong.** {exc}"}


prompt = st.chat_input("Ask about your company documents")
prompt = prompt or st.session_state.pop("pending_prompt", None)

if not st.session_state.messages and not prompt:
    st.html("""<div class="hero"><h1>How can I help you today?</h1>
        <p>Ask anything about the documents in the knowledge base. Every answer is grounded
        in your documents and cites its sources.</p></div>""")
    cols = st.columns(2)
    for i, suggestion in enumerate(SUGGESTIONS):
        with cols[i % 2]:
            if st.button(suggestion, key=f"suggest_{i}", use_container_width=True):
                st.session_state.pending_prompt = suggestion
                st.rerun()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            render_assistant_extras(msg)

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.spinner("Searching the knowledge base...", show_time=True):
            msg = ask(prompt)
        st.markdown(msg["content"])
        render_assistant_extras(msg)
    st.session_state.messages.append(msg)
