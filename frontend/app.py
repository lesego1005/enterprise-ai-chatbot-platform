"""Streamlit entry point: theme, navigation and shared sidebar. Pages live in views/."""
import uuid

import streamlit as st

from utils import ASSETS, EMBED_BACKEND, apply_theme, get_health, sidebar_status, start_embedded_backend

st.set_page_config(page_title="Enterprise Assistant", page_icon=str(ASSETS / "icon.svg"),
                   layout="wide", initial_sidebar_state="expanded")
apply_theme()

if EMBED_BACKEND and (startup_error := start_embedded_backend()):
    st.error("The assistant's backend failed to start.", icon=":material/error:")
    with st.expander("Details"):
        st.code(startup_error[-3000:])

st.logo(str(ASSETS / "logo.svg"), icon_image=str(ASSETS / "icon.svg"), size="large")

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    st.session_state.messages = []

st.session_state.health = get_health()

chat = st.Page("views/chat.py", title="Chat", icon=":material/chat_bubble:", default=True)
pages = [
    chat,
    st.Page("views/documents.py", title="Knowledge base", icon=":material/folder_open:"),
    st.Page("views/analytics.py", title="Analytics", icon=":material/monitoring:"),
]
page = st.navigation(pages, position="hidden")  # custom sidebar below, ChatGPT-style order

with st.sidebar:
    if st.button("New chat", icon=":material/edit_square:", use_container_width=True):
        st.session_state.messages = []
        st.session_state.session_id = str(uuid.uuid4())
        st.switch_page(chat)
    for p in pages:
        st.page_link(p, use_container_width=True)
    st.html('<div style="height: 1.5rem"></div>')
    sidebar_status(st.session_state.health)

page.run()
