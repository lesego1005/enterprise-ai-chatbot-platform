"""Page 2 — Document management: upload files into the knowledge base."""
import pandas as pd
import streamlit as st

from utils import APIError, api_get, api_post, backend_status_sidebar

st.set_page_config(page_title="Documents", page_icon="📁", layout="wide")
st.title("📁 Knowledge Base — Document Management")
st.caption("Upload PDF, TXT or Markdown files. They are chunked, embedded and indexed in Pinecone.")

backend_status_sidebar()

files = st.file_uploader(
    "Choose documents", type=["pdf", "txt", "md"], accept_multiple_files=True
)

if files and st.button("Upload & index", type="primary"):
    progress = st.progress(0.0)
    for i, f in enumerate(files, start=1):
        with st.spinner(f"Processing {f.name}..."):
            try:
                res = api_post("/documents/upload", files={"file": (f.name, f.getvalue())})
                st.success(f"**{res['filename']}** indexed — {res['chunks_created']} chunks")
            except APIError as exc:
                st.error(f"**{f.name}** failed: {exc}")
        progress.progress(i / len(files))

st.divider()
st.subheader("Indexed documents")
try:
    docs = api_get("/documents")
    if docs:
        df = pd.DataFrame(docs)[["filename", "chunk_count", "uploaded_at"]]
        df["uploaded_at"] = pd.to_datetime(df["uploaded_at"]).dt.strftime("%Y-%m-%d %H:%M")
        df.columns = ["File", "Chunks", "Uploaded (UTC)"]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No documents indexed yet. Try the samples in `data/sample_docs/`.")
except APIError as exc:
    st.error(str(exc))
