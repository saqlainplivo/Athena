import logging
from collections import defaultdict
from typing import Any, Dict, List, Optional

import tiktoken

from app.models.schemas import Chunk

logger = logging.getLogger(__name__)

enc = tiktoken.get_encoding("cl100k_base")


def _safe(val: Any, default: str = "N/A") -> str:
    if val is None or (isinstance(val, float) and str(val) == "nan"):
        return default
    return str(val).strip() or default


def _minutes_to_hours(val: Any) -> str:
    if val is None:
        return "N/A"
    try:
        hours = round(int(val) / 60, 1)
        return f"{hours}"
    except (ValueError, TypeError):
        return "N/A"


def _token_count(text: str) -> int:
    return len(enc.encode(text))


class TicketChunker:
    """Produces semantically rich text chunks from ticket data using 3 strategies."""

    def chunk_ticket_atomic(self, ticket: dict) -> List[Chunk]:
        """Creates a single dense narrative chunk per ticket."""
        tid = ticket.get("id", "?")
        product = _safe(ticket.get("product"))
        issue_type = _safe(ticket.get("issue_type"))
        priority = _safe(ticket.get("priority"))
        org = _safe(ticket.get("organization"))
        segment = _safe(ticket.get("segment"))
        assignee = _safe(ticket.get("assignee"))
        group = _safe(ticket.get("group_name"))
        created = _safe(ticket.get("created_at"))
        satisfaction = _safe(ticket.get("satisfaction"))
        shift = _safe(ticket.get("shift"))
        country = _safe(ticket.get("country"))
        carrier = "Yes" if ticket.get("carrier_ticket") else "No"
        subject = _safe(ticket.get("subject"))
        status = _safe(ticket.get("status"))
        support_tier = _safe(ticket.get("support_tier"))
        risk_status = _safe(ticket.get("risk_status"))
        revenue_tier = _safe(ticket.get("revenue_tier"))

        fr_h = _minutes_to_hours(ticket.get("first_reply_minutes"))
        res_h = _minutes_to_hours(ticket.get("full_resolution_minutes"))
        agent_h = _minutes_to_hours(ticket.get("agent_wait_minutes"))
        cust_h = _minutes_to_hours(ticket.get("requester_wait_minutes"))

        tags_list = ticket.get("tags", [])
        tags_str = ", ".join(tags_list[:10]) if tags_list else "none"

        created_month = ""
        if ticket.get("created_at"):
            try:
                import pandas as pd
                dt = pd.to_datetime(ticket["created_at"])
                created_month = dt.strftime("%Y-%m")
            except Exception:
                pass

        text = (
            f"Ticket #{tid} | {product} | {issue_type} | {priority}\n"
            f"Customer: {org} ({segment}) | Assignee: {assignee} ({group})\n"
            f"Status: {status} | Tier: {support_tier} | Risk: {risk_status} | Revenue: {revenue_tier}\n"
            f"Created: {created} | Resolved in: {res_h}h | CSAT: {satisfaction}\n"
            f"Region: {shift} | Country: {country} | Carrier ticket: {carrier}\n"
            f"Issue summary: {subject}\n"
            f"Tags: {tags_str}\n"
            f"Resolution path: First reply in {fr_h}h, full resolution {res_h}h.\n"
            f"Agent wait: {agent_h}h | Customer wait: {cust_h}h"
        )

        metadata = {
            "ticket_id": tid,
            "product": product,
            "issue_type": issue_type,
            "priority": priority,
            "status": status,
            "shift": shift,
            "country": country,
            "assignee": assignee,
            "group": group,
            "segment": segment,
            "satisfaction": satisfaction,
            "created_month": created_month,
            "resolution_hours": res_h,
            "first_reply_hours": fr_h,
            "carrier_ticket": carrier,
            "risk_status": risk_status,
            "revenue_tier": revenue_tier,
            "org": org,
            "support_tier": support_tier,
        }

        return [
            Chunk(
                chunk_id=f"ticket_{tid}_atomic_0",
                ticket_id=tid,
                chunk_index=0,
                text=text,
                metadata=metadata,
                chunk_type="atomic",
            )
        ]

    def chunk_ticket_field_groups(self, ticket: dict) -> List[Chunk]:
        """Creates 3-4 focused chunks per ticket for multi-aspect retrieval."""
        tid = ticket.get("id", "?")
        product = _safe(ticket.get("product"))
        issue_type = _safe(ticket.get("issue_type"))
        priority = _safe(ticket.get("priority"))
        org = _safe(ticket.get("organization"))
        segment = _safe(ticket.get("segment"))
        assignee = _safe(ticket.get("assignee"))
        group = _safe(ticket.get("group_name"))
        status = _safe(ticket.get("status"))
        support_tier = _safe(ticket.get("support_tier"))
        risk_status = _safe(ticket.get("risk_status"))
        revenue_tier = _safe(ticket.get("revenue_tier"))
        satisfaction = _safe(ticket.get("satisfaction"))
        shift = _safe(ticket.get("shift"))
        country = _safe(ticket.get("country"))
        subject = _safe(ticket.get("subject"))
        created = _safe(ticket.get("created_at"))
        carrier = "Yes" if ticket.get("carrier_ticket") else "No"

        fr_h = _minutes_to_hours(ticket.get("first_reply_minutes"))
        res_h = _minutes_to_hours(ticket.get("full_resolution_minutes"))
        agent_h = _minutes_to_hours(ticket.get("agent_wait_minutes"))
        cust_h = _minutes_to_hours(ticket.get("requester_wait_minutes"))

        tags_list = ticket.get("tags", [])
        tags_str = ", ".join(tags_list[:10]) if tags_list else "none"

        created_month = ""
        if ticket.get("created_at"):
            try:
                import pandas as pd
                dt = pd.to_datetime(ticket["created_at"])
                created_month = dt.strftime("%Y-%m")
            except Exception:
                pass

        base_meta = {
            "ticket_id": tid, "product": product, "issue_type": issue_type,
            "priority": priority, "status": status, "shift": shift,
            "country": country, "assignee": assignee, "group": group,
            "segment": segment, "satisfaction": satisfaction,
            "created_month": created_month, "resolution_hours": res_h,
            "first_reply_hours": fr_h, "carrier_ticket": carrier,
            "risk_status": risk_status, "revenue_tier": revenue_tier,
            "org": org, "support_tier": support_tier,
        }

        chunks = []

        # Chunk 1: Identity + classification
        text1 = (
            f"Ticket #{tid} — Classification & Identity\n"
            f"Product: {product} | Issue Type: {issue_type} | Priority: {priority}\n"
            f"Customer: {org} (Segment: {segment}, Revenue: {revenue_tier})\n"
            f"Status: {status} | Risk: {risk_status}\n"
            f"Subject: {subject}"
        )
        chunks.append(Chunk(
            chunk_id=f"ticket_{tid}_fg_0", ticket_id=tid, chunk_index=0,
            text=text1, metadata={**base_meta, "chunk_aspect": "classification"},
            chunk_type="field_group",
        ))

        # Chunk 2: Timing + SLA
        text2 = (
            f"Ticket #{tid} — Timing & SLA Performance\n"
            f"Created: {created} | CSAT: {satisfaction}\n"
            f"First reply: {fr_h}h | Full resolution: {res_h}h\n"
            f"Agent wait: {agent_h}h | Customer wait: {cust_h}h\n"
            f"Product: {product} | Priority: {priority}"
        )
        chunks.append(Chunk(
            chunk_id=f"ticket_{tid}_fg_1", ticket_id=tid, chunk_index=1,
            text=text2, metadata={**base_meta, "chunk_aspect": "timing"},
            chunk_type="field_group",
        ))

        # Chunk 3: Routing + assignment
        text3 = (
            f"Ticket #{tid} — Routing & Assignment\n"
            f"Assignee: {assignee} | Group: {group}\n"
            f"Support Tier: {support_tier} | Shift: {shift}\n"
            f"Region/Country: {country} | Carrier ticket: {carrier}\n"
            f"Product: {product}"
        )
        chunks.append(Chunk(
            chunk_id=f"ticket_{tid}_fg_2", ticket_id=tid, chunk_index=2,
            text=text3, metadata={**base_meta, "chunk_aspect": "routing"},
            chunk_type="field_group",
        ))

        # Chunk 4: Context (tags, subject detail)
        text4 = (
            f"Ticket #{tid} — Context & Tags\n"
            f"Subject: {subject}\n"
            f"Tags: {tags_str}\n"
            f"Country: {country} | Carrier ticket: {carrier}\n"
            f"Product: {product} | Issue: {issue_type}"
        )
        chunks.append(Chunk(
            chunk_id=f"ticket_{tid}_fg_3", ticket_id=tid, chunk_index=3,
            text=text4, metadata={**base_meta, "chunk_aspect": "context"},
            chunk_type="field_group",
        ))

        return chunks

    def chunk_aggregate_themes(self, tickets: List[dict]) -> List[Chunk]:
        """Creates thematic summary chunks for high-level pattern retrieval."""
        chunks = []

        # Group by product
        by_product = defaultdict(list)
        by_assignee = defaultdict(list)
        by_month = defaultdict(list)
        by_issue = defaultdict(list)

        for t in tickets:
            product = _safe(t.get("product"))
            if product != "N/A":
                by_product[product].append(t)

            assignee = _safe(t.get("assignee"))
            if assignee != "N/A":
                by_assignee[assignee].append(t)

            if t.get("created_at"):
                try:
                    import pandas as pd
                    dt = pd.to_datetime(t["created_at"])
                    month = dt.strftime("%Y-%m")
                    by_month[month].append(t)
                except Exception:
                    pass

            issue = _safe(t.get("issue_type"))
            if issue != "N/A":
                by_issue[issue].append(t)

        # Product summary chunks
        for product, tix in by_product.items():
            avg_res = self._avg_field(tix, "full_resolution_minutes")
            avg_fr = self._avg_field(tix, "first_reply_minutes")
            sat_dist = self._satisfaction_dist(tix)
            top_issues = self._top_values(tix, "issue_type", 5)
            top_assignees = self._top_values(tix, "assignee", 5)

            text = (
                f"Product Summary: {product}\n"
                f"Total tickets: {len(tix)}\n"
                f"Average resolution time: {_minutes_to_hours(avg_res)}h | "
                f"Average first reply: {_minutes_to_hours(avg_fr)}h\n"
                f"Satisfaction distribution: {sat_dist}\n"
                f"Top issue types: {top_issues}\n"
                f"Top assignees: {top_assignees}"
            )
            chunks.append(Chunk(
                chunk_id=f"agg_product_{product.replace(' ', '_').lower()}",
                chunk_index=0, text=text,
                metadata={"product": product, "chunk_aspect": "product_summary",
                           "ticket_count": len(tix)},
                chunk_type="aggregate",
            ))

        # Assignee summary chunks
        for assignee, tix in by_assignee.items():
            avg_res = self._avg_field(tix, "full_resolution_minutes")
            sat_dist = self._satisfaction_dist(tix)
            products = self._top_values(tix, "product", 3)

            text = (
                f"Agent Summary: {assignee}\n"
                f"Total tickets handled: {len(tix)}\n"
                f"Average resolution time: {_minutes_to_hours(avg_res)}h\n"
                f"Satisfaction distribution: {sat_dist}\n"
                f"Products handled: {products}"
            )
            chunks.append(Chunk(
                chunk_id=f"agg_assignee_{assignee.replace(' ', '_').lower()}",
                chunk_index=0, text=text,
                metadata={"assignee": assignee, "chunk_aspect": "agent_summary",
                           "ticket_count": len(tix)},
                chunk_type="aggregate",
            ))

        # Monthly summary chunks
        for month, tix in sorted(by_month.items()):
            avg_res = self._avg_field(tix, "full_resolution_minutes")
            sat_dist = self._satisfaction_dist(tix)
            top_products = self._top_values(tix, "product", 5)

            text = (
                f"Monthly Summary: {month}\n"
                f"Total tickets: {len(tix)}\n"
                f"Average resolution time: {_minutes_to_hours(avg_res)}h\n"
                f"Satisfaction distribution: {sat_dist}\n"
                f"Top products: {top_products}"
            )
            chunks.append(Chunk(
                chunk_id=f"agg_month_{month}",
                chunk_index=0, text=text,
                metadata={"created_month": month, "chunk_aspect": "monthly_summary",
                           "ticket_count": len(tix)},
                chunk_type="aggregate",
            ))

        # Issue type summary chunks
        for issue, tix in by_issue.items():
            avg_res = self._avg_field(tix, "full_resolution_minutes")
            top_products = self._top_values(tix, "product", 3)
            top_countries = self._top_values(tix, "country", 3)

            text = (
                f"Issue Type Summary: {issue}\n"
                f"Total tickets: {len(tix)}\n"
                f"Average resolution time: {_minutes_to_hours(avg_res)}h\n"
                f"Affected products: {top_products}\n"
                f"Top countries: {top_countries}"
            )
            chunks.append(Chunk(
                chunk_id=f"agg_issue_{issue.replace(' ', '_').lower()}",
                chunk_index=0, text=text,
                metadata={"issue_type": issue, "chunk_aspect": "issue_summary",
                           "ticket_count": len(tix)},
                chunk_type="aggregate",
            ))

        logger.info(f"Created {len(chunks)} aggregate theme chunks")
        return chunks

    def select_strategy(self, ticket: dict) -> str:
        """Route tickets to chunking strategy."""
        res_min = ticket.get("full_resolution_minutes")
        if res_min:
            try:
                if int(res_min) > 72 * 60:
                    return "field_groups"
            except (ValueError, TypeError):
                pass

        # Check content size
        atomic_chunks = self.chunk_ticket_atomic(ticket)
        if atomic_chunks and _token_count(atomic_chunks[0].text) < 100:
            return "atomic"

        return "field_groups"

    def chunk_tickets(self, tickets: List[dict]) -> List[Chunk]:
        """Run all chunking strategies and return combined chunks."""
        all_chunks = []

        for ticket in tickets:
            strategy = self.select_strategy(ticket)
            if strategy == "atomic":
                all_chunks.extend(self.chunk_ticket_atomic(ticket))
            else:
                all_chunks.extend(self.chunk_ticket_field_groups(ticket))

        # Add aggregate chunks
        if tickets:
            all_chunks.extend(self.chunk_aggregate_themes(tickets))

        logger.info(f"Total chunks created: {len(all_chunks)}")
        return all_chunks

    @staticmethod
    def _avg_field(tickets: List[dict], field: str) -> Optional[int]:
        vals = []
        for t in tickets:
            v = t.get(field)
            if v is not None:
                try:
                    vals.append(int(v))
                except (ValueError, TypeError):
                    pass
        return int(sum(vals) / len(vals)) if vals else None

    @staticmethod
    def _satisfaction_dist(tickets: List[dict]) -> str:
        counts = defaultdict(int)
        for t in tickets:
            s = _safe(t.get("satisfaction"))
            counts[s] += 1
        parts = [f"{k}: {v}" for k, v in sorted(counts.items(), key=lambda x: -x[1])[:4]]
        return ", ".join(parts)

    @staticmethod
    def _top_values(tickets: List[dict], field: str, n: int) -> str:
        counts = defaultdict(int)
        for t in tickets:
            v = _safe(t.get(field))
            if v != "N/A":
                counts[v] += 1
        top = sorted(counts.items(), key=lambda x: -x[1])[:n]
        return ", ".join(f"{k} ({v})" for k, v in top)
