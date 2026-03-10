import json
import logging
from typing import List, Optional

from openai import AsyncOpenAI

from app.config import settings
from app.models.schemas import (
    Aggregation, ChartConfig, IntentType, QueryFilters, QueryIntent,
)

logger = logging.getLogger(__name__)

CLASSIFICATION_PROMPT = """You are a query intent classifier for a support ticket analytics platform.
Analyze the user's query and classify it into one of these intents:

INTENTS:
- TEXT_ANSWER: Factual, comparative, diagnostic, or trend questions needing a text response.
  Examples: "What was the average resolution time?", "Why are calls failing in the UK?"
- CHART_BAR: Queries asking for bar chart comparisons.
  Examples: "Show ticket volume by product", "Compare agent workloads"
- CHART_PIE: Queries asking for distribution/proportion views.
  Examples: "Distribution of tickets by shift", "Satisfaction breakdown"
- CHART_LINE: Queries asking for time-series trends.
  Examples: "Trend of tickets over time", "Resolution time trend by month"
- CHART_SCATTER: Queries asking for correlation plots.
  Examples: "Plot first reply vs resolution time"
- CHART_TABLE: Queries asking for tabular data listings.
  Examples: "List all tickets for Kixie", "Show open tickets assigned to Vedik"
- HYBRID: Queries wanting both explanation AND visualization.
  Examples: "Explain the delivery issue trend and show a chart"

Also extract any filters and aggregation hints from the query.

Respond with ONLY a JSON object (no markdown, no explanation):
{
  "intent": "TEXT_ANSWER|CHART_BAR|CHART_PIE|CHART_LINE|CHART_SCATTER|CHART_TABLE|HYBRID",
  "filters": {
    "product": null or string,
    "assignee": null or string,
    "shift": null or string,
    "date_from": null or "YYYY-MM-DD",
    "date_to": null or "YYYY-MM-DD",
    "country": null or string,
    "issue_type": null or string,
    "priority": null or string,
    "segment": null or string
  },
  "aggregation": {
    "group_by": null or string (e.g. "product", "assignee", "month"),
    "metric": null or string (e.g. "count", "avg_resolution", "csat"),
    "time_period": null or string (e.g. "monthly", "weekly")
  },
  "chart_config": {
    "x_axis": null or string,
    "y_axis": null or string,
    "title": null or string
  },
  "needs_retrieval": true or false
}"""


class QueryRouter:
    """Classifies user queries to determine response strategy."""

    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    async def classify(
        self, query: str, conversation_history: Optional[List[dict]] = None
    ) -> QueryIntent:
        """Classify the query intent using GPT-4o."""
        messages = [{"role": "system", "content": CLASSIFICATION_PROMPT}]

        if conversation_history:
            for turn in conversation_history[-3:]:
                messages.append({"role": "user", "content": turn.get("user", "")})
                messages.append({"role": "assistant", "content": turn.get("assistant", "")[:200]})

        messages.append({"role": "user", "content": query})

        try:
            response = await self.client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=messages,
                temperature=0.0,
                max_tokens=500,
                response_format={"type": "json_object"},
            )

            raw = response.choices[0].message.content.strip()
            data = json.loads(raw)

            intent_str = data.get("intent", "TEXT_ANSWER")
            try:
                intent = IntentType(intent_str)
            except ValueError:
                intent = IntentType.TEXT_ANSWER

            filters_data = data.get("filters", {})
            filters = QueryFilters(**{k: v for k, v in filters_data.items() if v is not None})

            agg_data = data.get("aggregation", {})
            aggregation = Aggregation(**{k: v for k, v in agg_data.items() if v is not None}) if any(agg_data.values()) else None

            chart_data = data.get("chart_config", {})
            chart_config = ChartConfig(**{k: v for k, v in chart_data.items() if v is not None}) if any(chart_data.values()) else None

            result = QueryIntent(
                intent=intent,
                filters=filters,
                aggregation=aggregation,
                chart_config=chart_config,
                needs_retrieval=data.get("needs_retrieval", True),
            )
            logger.info(f"Query classified: intent={intent.value}, needs_retrieval={result.needs_retrieval}")
            return result

        except Exception as e:
            logger.error(f"Query classification failed: {e}")
            return QueryIntent(intent=IntentType.TEXT_ANSWER, needs_retrieval=True)
