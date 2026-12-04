"""Page 3 — Outcome KPI dashboard: adoption, efficiency, quality."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils import APIError, api_get, backend_status_sidebar

st.set_page_config(page_title="KPI Dashboard", page_icon="📊", layout="wide")
st.title("📊 AI Chatbot — Outcome KPI Dashboard")
st.caption("Real-time tracking of adoption, resolution rate and quality metrics.")

backend_status_sidebar()

TARGETS = {"resolution_rate": 85.0, "response_time_ms": 3000, "quality": 4.0}

try:
    kpis = api_get("/analytics/kpis")
    trends = pd.DataFrame(api_get("/analytics/trends", days=14))
    questions = api_get("/analytics/top-questions", limit=10)
    sources = pd.DataFrame(api_get("/analytics/source-usage"))
except APIError as exc:
    st.error(f"Cannot load analytics: {exc}")
    st.info("Start the backend with: `uvicorn backend.main:app --reload`")
    st.stop()

# ── Row 1: headline KPIs ──────────────────────────────────────────────────────
has_data = kpis["total_conversations"] > 0
if not has_data:
    st.info("No conversations logged yet — ask questions on the chat page to populate the KPIs.")

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total Conversations", kpis["total_conversations"],
          help="Adoption KPI: total interactions logged")
c2.metric("Unique Sessions", kpis["unique_sessions"], help="Adoption KPI: distinct user sessions")
c3.metric("Resolution Rate", f"{kpis['resolution_rate']}%",
          delta=f"{kpis['resolution_rate'] - TARGETS['resolution_rate']:+.1f} vs 85% target"
          if has_data else None,
          help="Efficiency KPI: % of questions answered from documents")
c4.metric("Avg Response Time", f"{int(kpis['avg_response_time_ms'])} ms",
          delta=f"{int(kpis['avg_response_time_ms'] - TARGETS['response_time_ms']):+d} ms vs target"
          if has_data else None,
          delta_color="inverse", help="Performance KPI: time to generate an answer")
c5.metric("Avg Quality Score", f"{kpis['avg_quality_score']} / 5",
          help=f"Quality KPI: user star rating ({kpis['rated_conversations']} ratings)")

st.caption(f"📚 {kpis['documents_indexed']} documents indexed · "
           f"{kpis['documents_cited']} cited in answers")
st.divider()

# ── Row 2: trends ─────────────────────────────────────────────────────────────
left, right = st.columns(2)
with left:
    st.subheader("Daily usage (adoption)")
    fig = px.bar(trends, x="date", y="conversations", labels={"date": "", "conversations": "Conversations"})
    fig.update_layout(height=320, margin=dict(t=10, b=10))
    st.plotly_chart(fig, use_container_width=True)
with right:
    st.subheader("Daily resolution rate (efficiency)")
    fig = go.Figure(go.Scatter(x=trends["date"], y=trends["resolution_rate"],
                               mode="lines+markers", connectgaps=True, name="Resolution %"))
    fig.add_hline(y=TARGETS["resolution_rate"], line_dash="dash", annotation_text="Target 85%")
    fig.update_layout(height=320, margin=dict(t=10, b=10), yaxis=dict(range=[0, 105], title="%"))
    st.plotly_chart(fig, use_container_width=True)

# ── Row 3: topics & knowledge gaps ────────────────────────────────────────────
left, right = st.columns(2)
with left:
    st.subheader("Most queried topics")
    if questions["top_questions"]:
        st.dataframe(pd.DataFrame(questions["top_questions"]), hide_index=True,
                     use_container_width=True)
    else:
        st.info("No questions yet.")
with right:
    st.subheader("Knowledge gaps (unanswered)")
    st.caption("Questions the knowledge base could not answer — candidates for new documents.")
    if questions["knowledge_gaps"]:
        st.dataframe(pd.DataFrame(questions["knowledge_gaps"]), hide_index=True,
                     use_container_width=True)
    else:
        st.success("No knowledge gaps recorded.")

if not sources.empty:
    st.subheader("Document citations (knowledge base health)")
    fig = px.bar(sources, x="citations", y="document", orientation="h")
    fig.update_layout(height=max(200, 40 * len(sources)), margin=dict(t=10, b=10),
                      yaxis=dict(autorange="reversed", title=""))
    st.plotly_chart(fig, use_container_width=True)

st.divider()
st.subheader("KPI Framework")
st.markdown("""
| KPI | Definition | Target | Business Value |
|-----|-----------|--------|----------------|
| Adoption | Total conversations per day | > 50 / day | Measures user uptake |
| Resolution Rate | % questions answered from docs | > 85% | Measures knowledge coverage |
| Response Time | Milliseconds to generate answer | < 3000 ms | Measures user experience |
| Quality Score | Average user star rating | > 4.0 / 5 | Measures answer accuracy |
| Document Coverage | Unique docs referenced in answers | Growing | Measures knowledge base health |
""")
