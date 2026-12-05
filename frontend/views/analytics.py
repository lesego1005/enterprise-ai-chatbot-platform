"""Analytics: outcome KPIs for adoption, efficiency and answer quality."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils import APIError, api_get, page_header

page_header("Analytics", "Adoption, resolution rate and answer quality, tracked from every conversation.")

TARGETS = {"resolution_rate": 85.0, "response_time_ms": 3000, "quality": 4.0}
ACCENT, MUTED, GRID = "#2563EB", "#9CA3AF", "#EEEDEA"


def style(fig: go.Figure, height: int = 300) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(t=8, b=8, l=8, r=8),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", size=12, color="#3A3A3A"),
        showlegend=False, hoverlabel=dict(bgcolor="white", font_size=12),
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, title=None)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


try:
    kpis = api_get("/analytics/kpis")
    trends = pd.DataFrame(api_get("/analytics/trends", days=14))
    questions = api_get("/analytics/top-questions", limit=10)
    sources = pd.DataFrame(api_get("/analytics/source-usage"))
except APIError as exc:
    st.error(f"Cannot load analytics: {exc}", icon=":material/error:")
    st.stop()

has_data = kpis["total_conversations"] > 0
if not has_data:
    st.info("No conversations yet. Ask a question in Chat to populate the dashboard.",
            icon=":material/info:")

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Conversations", kpis["total_conversations"], help="Adoption: total questions asked")
c2.metric("Sessions", kpis["unique_sessions"], help="Adoption: distinct chat sessions")
c3.metric("Resolution rate", f"{kpis['resolution_rate']}%",
          delta=f"{kpis['resolution_rate'] - TARGETS['resolution_rate']:+.1f} pts"
          if has_data else None,
          help="Efficiency: share of questions answered from the documents (target 85%)")
c4.metric("Avg response", f"{kpis['avg_response_time_ms'] / 1000:.1f}s",
          delta=f"{(kpis['avg_response_time_ms'] - TARGETS['response_time_ms']) / 1000:+.1f}s"
          if has_data else None, delta_color="inverse",
          help="Performance: time to generate an answer (target under 3s)")
c5.metric("Quality", f"{kpis['avg_quality_score']:.1f} / 5",
          help=f"Quality: average user rating ({kpis['rated_conversations']} ratings, target 4.0)")

st.caption(f"{kpis['documents_indexed']} documents indexed, "
           f"{kpis['documents_cited']} cited in answers")

left, right = st.columns(2)
with left, st.container(border=True):
    st.markdown("**Daily conversations**")
    fig = px.bar(trends, x="date", y="conversations", color_discrete_sequence=[ACCENT])
    fig.update_traces(marker_cornerradius=4, hovertemplate="%{x}<br>%{y} conversations")
    st.plotly_chart(style(fig).update_yaxes(title=None), use_container_width=True)
with right, st.container(border=True):
    st.markdown("**Daily resolution rate**")
    fig = go.Figure(go.Scatter(
        x=trends["date"], y=trends["resolution_rate"], mode="lines+markers", connectgaps=True,
        line=dict(color=ACCENT, width=2), marker=dict(size=6),
        hovertemplate="%{x}<br>%{y:.0f}% resolved<extra></extra>"))
    fig.add_hline(y=TARGETS["resolution_rate"], line_dash="dot", line_color=MUTED,
                  annotation_text="Target 85%", annotation_font_color=MUTED)
    st.plotly_chart(style(fig).update_yaxes(range=[0, 105], ticksuffix="%"),
                    use_container_width=True)

left, right = st.columns(2)
with left, st.container(border=True):
    st.markdown("**Most asked questions**")
    if questions["top_questions"]:
        st.dataframe(pd.DataFrame(questions["top_questions"]), hide_index=True,
                     use_container_width=True,
                     column_config={"question": "Question", "count": "Asked"})
    else:
        st.caption("No questions yet.")
with right, st.container(border=True):
    st.markdown("**Knowledge gaps**")
    st.caption("Questions the documents could not answer: candidates for new content.")
    if questions["knowledge_gaps"]:
        st.dataframe(pd.DataFrame(questions["knowledge_gaps"]), hide_index=True,
                     use_container_width=True,
                     column_config={"question": "Question", "count": "Asked"})
    else:
        st.caption("No knowledge gaps recorded.")

if not sources.empty:
    with st.container(border=True):
        st.markdown("**Citations by document**")
        fig = px.bar(sources, x="citations", y="document", orientation="h",
                     color_discrete_sequence=[ACCENT])
        fig.update_traces(marker_cornerradius=4, hovertemplate="%{y}<br>%{x} citations<extra></extra>")
        style(fig, height=max(180, 44 * len(sources)))
        fig.update_yaxes(autorange="reversed", title=None, gridcolor="rgba(0,0,0,0)")
        fig.update_xaxes(showgrid=True, gridcolor=GRID, title=None)
        st.plotly_chart(fig, use_container_width=True)

with st.expander("KPI framework"):
    st.markdown("""
| KPI | Definition | Target | Business value |
|-----|-----------|--------|----------------|
| Adoption | Conversations per day | > 50 / day | User uptake |
| Resolution rate | Questions answered from documents | > 85% | Knowledge coverage |
| Response time | Time to generate an answer | < 3 s | User experience |
| Quality score | Average user rating | > 4.0 / 5 | Answer accuracy |
| Document coverage | Unique documents cited | Growing | Knowledge base health |
""")
