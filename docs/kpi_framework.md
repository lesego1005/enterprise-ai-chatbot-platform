# KPI Framework

The platform measures outcomes, not just activity. Each KPI is computed from the conversation audit
log (SQLite locally, Postgres optional) and exposed through the `/analytics/*` endpoints that feed the KPI dashboard.

| KPI | Category | Definition | Target | Source |
|-----|----------|-----------|--------|--------|
| Total conversations | Adoption | Count of logged questions | > 50 / day | `conversations` rows |
| Unique sessions | Adoption | Distinct `session_id` values | Growing week-on-week | `conversations.session_id` |
| Resolution rate | Efficiency | % of questions answered from documents (`was_answered = true`) | > 85% | `conversations.was_answered` |
| Avg response time | Performance | Mean end-to-end RAG latency in ms | < 3000 ms | `conversations.response_time_ms` |
| Avg quality score | Quality | Mean user star rating (1–5) | > 4.0 | `conversations.quality_score` |
| Document coverage | KB health | Unique documents cited in answers vs. documents indexed | Growing | `source_documents`, `documents` |
| Knowledge gaps | KB health | Most frequent unanswered questions | Shrinking | `was_answered = false` |

## How `was_answered` is determined
A conversation is "answered" only when (a) at least one chunk was retrieved and (b) the model did not
return the fixed fallback message *"I could not find this information in the uploaded documents."*
Because the fallback text is prescribed in the system prompt, detection is deterministic.

## Tracking methodology
1. **Instrument** — every `/chat` call is logged with question, answer, sources, latency and outcome.
2. **Measure** — the dashboard reads live aggregates; daily trends cover the last 14 days.
3. **Act** — knowledge gaps drive which documents to add next; low quality scores trigger prompt review.
4. **Report** — KPI targets are shown against actuals for stakeholder reporting.

## Endpoints
| Endpoint | Returns |
|----------|---------|
| `GET /analytics/kpis` | Headline KPI values |
| `GET /analytics/trends?days=14` | Daily conversations + resolution rate |
| `GET /analytics/top-questions` | Most asked questions and knowledge gaps |
| `GET /analytics/source-usage` | Citation count per document |
| `POST /analytics/rate` | Records a 1–5 quality rating |
