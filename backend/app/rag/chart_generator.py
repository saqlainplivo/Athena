import json
import logging
from typing import List, Optional

from openai import AsyncOpenAI

from app.config import settings
from app.models.schemas import ChartSpec, QueryIntent, RetrievedChunk

logger = logging.getLogger(__name__)

CHART_GENERATION_PROMPT = """Based on the user's query and the retrieved context below, generate a chart specification.

User query: {query}
Intent: {intent}
Suggested chart config: {chart_config_hint}

Retrieved context:
{context}

Generate a JSON chart specification. Requirements:
- Extract or aggregate actual data from the context
- Choose the most appropriate chart type for the data
- Make the chart title specific and descriptive
- Include a "description" field explaining what the chart shows
- Ensure all data values are numbers (not strings)
- Sort data meaningfully (by value desc for bars, chronologically for lines)
- Limit to 15 data points max for readability
- Use this color palette: ["#10B981","#34D399","#6EE7B7","#F59E0B","#EF4444","#8B5CF6","#06B6D4","#EC4899","#FCD34D","#A78BFA"]

Output ONLY a valid JSON object with this schema:
{{
  "chart_type": "bar|line|pie|area|scatter|composed",
  "title": "string",
  "description": "string (1-2 sentences)",
  "data": [...],
  "x_key": "string",
  "y_key": "string",
  "color_key": null or "string",
  "colors": ["#hex", ...],
  "show_legend": true/false,
  "show_grid": true/false,
  "data_source": "rag|sql|computed"
}}

No markdown. No explanation. Only the JSON object."""


class ChartGenerator:
    """Converts LLM output into structured chart spec JSON."""

    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.OPENAI_MODEL

    async def generate(
        self,
        query: str,
        intent: QueryIntent,
        chunks: List[RetrievedChunk],
    ) -> Optional[ChartSpec]:
        """Generate a chart specification from retrieved context."""
        context_parts = []
        for i, chunk in enumerate(chunks):
            context_parts.append(f"[Source {i + 1}]\n{chunk.text}\n")
        context = "\n".join(context_parts)

        chart_hint = ""
        if intent.chart_config:
            chart_hint = json.dumps(intent.chart_config.model_dump(), default=str)
        if intent.aggregation:
            chart_hint += f" | Aggregation: {json.dumps(intent.aggregation.model_dump(), default=str)}"

        prompt = CHART_GENERATION_PROMPT.format(
            query=query,
            intent=intent.intent.value,
            chart_config_hint=chart_hint or "auto-detect",
            context=context,
        )

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a data visualization expert. Output only valid JSON."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
                max_tokens=2000,
                response_format={"type": "json_object"},
            )

            raw = response.choices[0].message.content.strip()
            data = json.loads(raw)

            spec = self._validate_chart_spec(data)
            if spec:
                logger.info(f"Generated {spec.chart_type} chart: {spec.title}")
            return spec

        except Exception as e:
            logger.error(f"Chart generation failed: {e}")
            return None

    def _validate_chart_spec(self, data: dict) -> Optional[ChartSpec]:
        """Validate and normalize the chart spec from LLM output."""
        try:
            chart_type = data.get("chart_type", "bar")
            valid_types = {"bar", "line", "pie", "area", "scatter", "composed"}
            if chart_type not in valid_types:
                chart_type = "bar"

            chart_data = data.get("data", [])
            if not chart_data or not isinstance(chart_data, list):
                logger.warning("Chart has no data")
                return None

            # Ensure numeric values
            x_key = data.get("x_key", "name")
            y_key = data.get("y_key", "value")

            cleaned_data = []
            for item in chart_data[:15]:
                if not isinstance(item, dict):
                    continue
                clean_item = {}
                for k, v in item.items():
                    if k == x_key:
                        clean_item[k] = str(v) if v is not None else "Unknown"
                    else:
                        try:
                            clean_item[k] = float(v) if v is not None else 0
                        except (ValueError, TypeError):
                            clean_item[k] = v
                cleaned_data.append(clean_item)

            if not cleaned_data:
                return None

            return ChartSpec(
                chart_type=chart_type,
                title=data.get("title", "Chart"),
                description=data.get("description", ""),
                data=cleaned_data,
                x_key=x_key,
                y_key=y_key,
                color_key=data.get("color_key"),
                colors=data.get("colors", ChartSpec.model_fields["colors"].default),
                show_legend=data.get("show_legend", True),
                show_grid=data.get("show_grid", True),
                data_source=data.get("data_source", "rag"),
            )

        except Exception as e:
            logger.error(f"Chart spec validation failed: {e}")
            return None
