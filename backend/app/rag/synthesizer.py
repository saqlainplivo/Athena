import logging
from typing import List, Optional

from openai import AsyncOpenAI

from app.config import settings
from app.models.schemas import Citation, RetrievedChunk

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are Plivo Support Intelligence — an expert AI analyst with deep knowledge of cloud communications support operations. You have been given retrieved context from a vector database of Plivo support tickets.

RULES:
1. Answer ONLY from the provided context. Never invent ticket IDs, statistics, or events.
2. Lead with the direct answer. Explain after.
3. When citing statistics, mention the time period and sample size.
4. Identify patterns, not just facts. Be analytical.
5. If you see anomalies (spike in call failures, unusual resolution times), call them out.
6. For "why" questions, reason through the evidence in context like a senior analyst.
7. Format: use markdown. Bold key numbers. Use bullet points for lists. Keep it tight.
8. At the end, add a sources line citing the top 3 most relevant ticket IDs.
9. If context is insufficient to answer well, say: "The available context shows X, but to fully answer this I'd need [what's missing]."

Conversation memory: You remember the last 10 turns of this conversation.
Build on previous answers. Don't repeat yourself unnecessarily."""


class Synthesizer:
    """LLM answer generation with citations from retrieved context."""

    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.OPENAI_MODEL

    async def synthesize(
        self,
        query: str,
        chunks: List[RetrievedChunk],
        conversation_history: Optional[List[dict]] = None,
    ) -> tuple[str, List[Citation]]:
        """Generate answer from retrieved context."""
        # Build context from chunks
        context_parts = []
        for i, chunk in enumerate(chunks):
            context_parts.append(f"[Source {i + 1}]\n{chunk.text}\n")
        context = "\n".join(context_parts)

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        if conversation_history:
            for turn in conversation_history[-10:]:
                if turn.get("user"):
                    messages.append({"role": "user", "content": turn["user"]})
                if turn.get("assistant"):
                    messages.append({"role": "assistant", "content": turn["assistant"][:500]})

        user_prompt = f"""Retrieved context:
{context}

User question: {query}

Provide a thorough, analytical answer based on the context above."""

        messages.append({"role": "user", "content": user_prompt})

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.2,
                max_tokens=2000,
            )

            answer = response.choices[0].message.content.strip()

            # Extract citations from chunks
            citations = []
            for chunk in chunks[:5]:
                ticket_id = chunk.metadata.get("ticket_id")
                citations.append(Citation(
                    ticket_id=int(ticket_id) if ticket_id and str(ticket_id).isdigit() else None,
                    relevance_score=round(chunk.score, 4),
                    snippet=chunk.text[:150],
                ))

            logger.info(f"Synthesized answer: {len(answer)} chars, {len(citations)} citations")
            return answer, citations

        except Exception as e:
            logger.error(f"Synthesis failed: {e}")
            return (
                "I encountered an error generating an answer. Please try again.",
                [],
            )

    async def synthesize_with_groq(
        self,
        query: str,
        chunks: List[RetrievedChunk],
        conversation_history: Optional[List[dict]] = None,
    ) -> tuple[str, List[Citation]]:
        """Fallback synthesis using Groq LLaMA for speed."""
        from groq import AsyncGroq

        context_parts = []
        for i, chunk in enumerate(chunks):
            context_parts.append(f"[Source {i + 1}]\n{chunk.text}\n")
        context = "\n".join(context_parts)

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.append({
            "role": "user",
            "content": f"Retrieved context:\n{context}\n\nUser question: {query}\n\nProvide an analytical answer.",
        })

        try:
            client = AsyncGroq(api_key=settings.GROQ_API_KEY)
            response = await client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=messages,
                temperature=0.2,
                max_tokens=2000,
            )

            answer = response.choices[0].message.content.strip()
            citations = [
                Citation(
                    ticket_id=int(c.metadata.get("ticket_id")) if c.metadata.get("ticket_id", "").isdigit() else None,
                    relevance_score=round(c.score, 4),
                    snippet=c.text[:150],
                )
                for c in chunks[:5]
            ]
            return answer, citations

        except Exception as e:
            logger.error(f"Groq synthesis failed: {e}")
            return "Synthesis failed with both primary and fallback models.", []
