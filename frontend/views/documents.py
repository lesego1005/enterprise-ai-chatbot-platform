"""Knowledge base: upload files and see what is indexed."""
import pandas as pd
import streamlit as st

from utils import APIError, api_get, api_post, page_header

page_header("Knowledge base",
            "PDF, TXT and Markdown files are split into chunks, embedded and indexed in Pinecone.")

health = st.session_state.get("health") or {}

with st.container(border=True):
    if health.get("demo_mode"):
        st.markdown("**Uploads are turned off in this public demo**")
        st.caption("The assistant answers from the sample policies listed below. Clone the "
                   "repository and run it locally to index your own documents.")
    else:
        files = st.file_uploader("Add documents", type=["pdf", "txt", "md"],
                                 accept_multiple_files=True)
        if files and st.button("Upload and index", type="primary", icon=":material/upload:"):
            progress = st.progress(0.0)
            for i, f in enumerate(files, start=1):
                with st.spinner(f"Indexing {f.name}..."):
                    try:
                        res = api_post("/documents/upload", files={"file": (f.name, f.getvalue())})
                        st.success(f"{res['filename']} indexed ({res['chunks_created']} chunks)",
                                   icon=":material/check_circle:")
                    except APIError as exc:
                        st.error(f"{f.name} failed: {exc}", icon=":material/error:")
                progress.progress(i / len(files))

st.markdown("#### Indexed documents")
try:
    docs = api_get("/documents")
except APIError as exc:
    st.error(str(exc), icon=":material/error:")
    st.stop()

if not docs:
    st.caption("No documents indexed yet. Try the samples in data/sample_docs/.")
else:
    df = pd.DataFrame(docs)[["filename", "chunk_count", "uploaded_at"]]
    df["uploaded_at"] = pd.to_datetime(df["uploaded_at"])
    st.dataframe(
        df, hide_index=True, use_container_width=True,
        column_config={
            "filename": st.column_config.TextColumn("File"),
            "chunk_count": st.column_config.NumberColumn("Chunks"),
            "uploaded_at": st.column_config.DatetimeColumn("Indexed (UTC)",
                                                           format="D MMM YYYY, HH:mm"),
        },
    )
