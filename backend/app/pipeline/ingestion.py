import hashlib
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import Ticket, TicketHash
from app.models.schemas import IngestionResult

logger = logging.getLogger(__name__)

# Column mapping from Zendesk CSV to clean field names
COLUMN_MAP = {
    "Id": "id",
    "Requester": "requester",
    "Requester email": "requester_email",
    "Requester domain": "requester_domain",
    "Requester external id": "external_id",
    "Assignee": "assignee",
    "Group": "group_name",
    "Subject": "subject",
    "Tags": "tags",
    "Status": "status",
    "Priority": "priority",
    "Product [list]": "product",
    "Product Type [list]": "issue_type",
    "Country [list]": "country",
    "Country (for SMS/Voice/ZT/PN/AM) [list]": "country_ai",
    "Shift [list]": "shift",
    "Customer Segment [list]": "segment",
    "Support Tier [list]": "support_tier",
    "Satisfaction Score": "satisfaction",
    "Carrier Ticket  [list]": "carrier_ticket_str",
    "Carrier Ticket (Powered by AI) [list]": "carrier_ticket_ai",
    "Organization": "organization",
    "Customer Risk Status [list]": "risk_status",
    "Revenue Tier [list]": "revenue_tier",
    "Created at": "created_at",
    "Updated at": "updated_at",
    "Solved at": "solved_at",
    "First reply time in minutes": "first_reply_minutes",
    "Full resolution time in minutes": "full_resolution_minutes",
    "Agent wait time in minutes": "agent_wait_minutes",
    "Requester wait time in minutes": "requester_wait_minutes",
    "Customer Priority [list]": "customer_priority",
    "Support Plan Type [list]": "support_plan",
    "Messaging Issue Type [list]": "messaging_issue_type",
    "Voice Issue Type [list]": "voice_issue_type",
    "SIP Trunking Type [list]": "sip_trunking_type",
    "Phone Numbers Type [list]": "phone_numbers_type",
    "Account Management Type [list]": "account_mgmt_type",
    "Billing & Payment Type [list]": "billing_type",
    "Resolution time": "resolution_time",
    "Reopens": "reopens",
    "Replies": "replies",
}

# Fields used for hash computation (detect changes)
HASH_FIELDS = [
    "id", "assignee", "group_name", "subject", "tags", "status",
    "priority", "product", "issue_type", "satisfaction", "solved_at",
    "first_reply_minutes", "full_resolution_minutes",
]


class CSVIngestionPipeline:
    """Handles incremental CSV ingestion with deduplication."""

    def __init__(self, db: AsyncSession, redis_client=None):
        self.db = db
        self.redis = redis_client

    async def publish_progress(self, run_id: str, pct: int, message: str):
        if self.redis:
            import json
            await self.redis.publish(
                f"pipeline:{run_id}",
                json.dumps({"type": "progress", "pct": pct, "message": message}),
            )

    async def ingest(self, file_path: str, run_id: str) -> Tuple[IngestionResult, pd.DataFrame, List[dict], List[dict]]:
        logger.info(f"[{run_id}] Starting CSV ingestion from {file_path}")
        result = IngestionResult()

        # 1. Parse CSV
        await self.publish_progress(run_id, 5, "Reading CSV file...")
        df = pd.read_csv(file_path, dtype=str, na_values=["-", "", "n/a", "N/A"])
        result.total = len(df)
        logger.info(f"[{run_id}] Parsed {result.total} rows from CSV")

        # 2. Normalize column names and rows
        await self.publish_progress(run_id, 10, f"Normalizing {result.total} rows...")
        normalized = []
        for _, row in df.iterrows():
            normed = self.normalize_row(row.to_dict())
            if normed and normed.get("id"):
                normalized.append(normed)

        logger.info(f"[{run_id}] Normalized {len(normalized)} valid rows")

        # 3. Compute hashes and diff against existing
        await self.publish_progress(run_id, 15, "Computing row hashes...")
        for ticket in normalized:
            ticket["row_hash"] = self._compute_hash(ticket)

        # 4. Query existing hashes from PostgreSQL
        existing_hashes = {}
        ticket_ids = [t["id"] for t in normalized if t["id"]]
        if ticket_ids:
            stmt = select(TicketHash.ticket_id, TicketHash.row_hash).where(
                TicketHash.ticket_id.in_(ticket_ids)
            )
            rows = await self.db.execute(stmt)
            existing_hashes = {r.ticket_id: r.row_hash for r in rows.fetchall()}

        # 5. Separate into new, updated, unchanged
        new_tickets = []
        updated_tickets = []
        for ticket in normalized:
            tid = ticket["id"]
            if tid not in existing_hashes:
                new_tickets.append(ticket)
            elif existing_hashes[tid] != ticket["row_hash"]:
                updated_tickets.append(ticket)

        result.new = len(new_tickets)
        result.updated = len(updated_tickets)
        result.skipped = result.total - result.new - result.updated

        await self.publish_progress(
            run_id, 20,
            f"Found {result.new} new, {result.updated} updated, {result.skipped} unchanged tickets",
        )
        logger.info(
            f"[{run_id}] Diff: new={result.new}, updated={result.updated}, "
            f"skipped={result.skipped}"
        )

        # Create normalized DataFrame for downstream pipeline
        all_changed = new_tickets + updated_tickets
        changed_df = pd.DataFrame(all_changed) if all_changed else pd.DataFrame()

        return result, changed_df, new_tickets, updated_tickets

    def normalize_row(self, row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Normalize a raw CSV row into a clean ticket dict."""
        clean: Dict[str, Any] = {}

        for csv_col, field_name in COLUMN_MAP.items():
            clean[field_name] = row.get(csv_col)

        # Parse ticket ID
        raw_id = clean.get("id")
        if raw_id:
            try:
                clean["id"] = int(float(str(raw_id).strip()))
            except (ValueError, TypeError):
                return None
        else:
            return None

        # Parse tags from space-separated string to list
        tags_raw = clean.get("tags", "")
        if tags_raw and isinstance(tags_raw, str):
            clean["tags"] = [t.strip() for t in tags_raw.split() if t.strip()]
        else:
            clean["tags"] = []

        # Parse dates (must be tz-aware for asyncpg + DateTime(timezone=True))
        for date_field in ["created_at", "updated_at", "solved_at"]:
            val = clean.get(date_field)
            if val and isinstance(val, str):
                try:
                    parsed = pd.to_datetime(val, utc=True)
                    clean[date_field] = parsed.to_pydatetime()
                except Exception:
                    clean[date_field] = None
            else:
                clean[date_field] = None

        # Parse integer fields
        for int_field in [
            "first_reply_minutes", "full_resolution_minutes",
            "agent_wait_minutes", "requester_wait_minutes",
            "reopens", "replies", "resolution_time",
        ]:
            val = clean.get(int_field)
            if val and isinstance(val, str):
                try:
                    clean[int_field] = int(float(val))
                except (ValueError, TypeError):
                    clean[int_field] = None
            elif val is None or (isinstance(val, float) and pd.isna(val)):
                clean[int_field] = None

        # Carrier ticket boolean
        ct = clean.get("carrier_ticket_str", "")
        ct_ai = clean.get("carrier_ticket_ai", "")
        carrier_val = ct_ai if ct_ai and str(ct_ai).lower() not in ("", "nan", "-") else ct
        clean["carrier_ticket"] = str(carrier_val).lower() in ("yes", "true", "1") if carrier_val else False

        # Country: prefer AI-tagged, fallback to manual
        country_ai = clean.get("country_ai")
        if country_ai and str(country_ai).lower() not in ("", "nan", "-"):
            clean["country"] = str(country_ai).strip()

        # Clean string fields
        for field in [
            "requester", "requester_email", "requester_domain", "assignee",
            "group_name", "subject", "status", "priority", "product",
            "issue_type", "country", "shift", "segment", "support_tier",
            "satisfaction", "organization", "risk_status", "revenue_tier",
        ]:
            val = clean.get(field)
            if val and isinstance(val, str):
                val = val.strip()
                if val.lower() in ("", "-", "nan", "n/a"):
                    clean[field] = None
                else:
                    clean[field] = val
            else:
                clean[field] = None

        # Derive issue_type from product-specific fields if not set
        if not clean.get("issue_type"):
            for fallback_field in [
                "messaging_issue_type", "voice_issue_type",
                "sip_trunking_type", "phone_numbers_type",
                "account_mgmt_type", "billing_type",
            ]:
                val = clean.get(fallback_field)
                if val and isinstance(val, str) and val.strip().lower() not in ("", "-", "nan"):
                    clean["issue_type"] = val.strip()
                    break

        # Store raw_data for any unmapped fields
        clean["raw_data"] = {
            k: v for k, v in row.items()
            if k not in COLUMN_MAP and v and str(v).strip() not in ("", "-", "nan")
        }

        return clean

    def _compute_hash(self, ticket: dict) -> str:
        """Compute SHA256 hash of key ticket fields for change detection."""
        parts = []
        for field in HASH_FIELDS:
            val = ticket.get(field, "")
            parts.append(str(val) if val is not None else "")
        content = "|".join(parts)
        return hashlib.sha256(content.encode()).hexdigest()

    @staticmethod
    def _safe_str(value: Any) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, float) and pd.isna(value):
            return None
        val = str(value).strip()
        if val.lower() in ("", "-", "nan", "n/a", "none"):
            return None
        return val

    @staticmethod
    def _safe_int(value: Any) -> Optional[int]:
        if value is None:
            return None
        if isinstance(value, float) and pd.isna(value):
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _safe_datetime(value: Any) -> Optional[datetime]:
        if value is None:
            return None
        if isinstance(value, float) and pd.isna(value):
            return None
        # Handle pandas Timestamp
        if isinstance(value, pd.Timestamp):
            if pd.isna(value):
                return None
            if value.tzinfo is None:
                value = value.tz_localize("UTC")
            return value.to_pydatetime()
        if isinstance(value, datetime):
            if value.tzinfo is None:
                from datetime import timezone
                return value.replace(tzinfo=timezone.utc)
            return value
        try:
            parsed = pd.to_datetime(value, utc=True, errors="coerce")
            if pd.isna(parsed):
                return None
            return parsed.to_pydatetime()
        except Exception:
            return None

    async def upsert_tickets_to_postgres(
        self, new_tickets: List[dict], updated_tickets: List[dict], embedding_model: str
    ):
        """Upsert ticket records and hashes into PostgreSQL."""
        logger.info(
            f"Upserting {len(new_tickets)} new + {len(updated_tickets)} updated tickets to Postgres"
        )

        for ticket in new_tickets:
            t = Ticket(
                id=ticket["id"],
                external_id=self._safe_str(ticket.get("external_id")),
                requester=self._safe_str(ticket.get("requester")),
                requester_email=self._safe_str(ticket.get("requester_email")),
                requester_domain=self._safe_str(ticket.get("requester_domain")),
                assignee=self._safe_str(ticket.get("assignee")),
                group_name=self._safe_str(ticket.get("group_name")),
                subject=self._safe_str(ticket.get("subject")),
                tags=ticket.get("tags", []),
                status=self._safe_str(ticket.get("status")),
                priority=self._safe_str(ticket.get("priority")),
                product=self._safe_str(ticket.get("product")),
                issue_type=self._safe_str(ticket.get("issue_type")),
                country=self._safe_str(ticket.get("country")),
                shift=self._safe_str(ticket.get("shift")),
                segment=self._safe_str(ticket.get("segment")),
                support_tier=self._safe_str(ticket.get("support_tier")),
                satisfaction=self._safe_str(ticket.get("satisfaction")),
                carrier_ticket=ticket.get("carrier_ticket", False),
                organization=self._safe_str(ticket.get("organization")),
                risk_status=self._safe_str(ticket.get("risk_status")),
                revenue_tier=self._safe_str(ticket.get("revenue_tier")),
                created_at=self._safe_datetime(ticket.get("created_at")),
                updated_at=self._safe_datetime(ticket.get("updated_at")),
                solved_at=self._safe_datetime(ticket.get("solved_at")),
                first_reply_minutes=self._safe_int(ticket.get("first_reply_minutes")),
                full_resolution_minutes=self._safe_int(ticket.get("full_resolution_minutes")),
                agent_wait_minutes=self._safe_int(ticket.get("agent_wait_minutes")),
                requester_wait_minutes=self._safe_int(ticket.get("requester_wait_minutes")),
                raw_data=ticket.get("raw_data", {}),
                row_hash=ticket["row_hash"],
            )
            self.db.add(t)

        for ticket in updated_tickets:
            stmt = select(Ticket).where(Ticket.id == ticket["id"])
            result = await self.db.execute(stmt)
            existing = result.scalar_one_or_none()
            if existing:
                for field in [
                    "assignee", "group_name", "subject", "status", "priority",
                    "product", "issue_type", "country", "shift", "segment",
                    "support_tier", "satisfaction", "organization",
                    "risk_status", "revenue_tier", "row_hash",
                ]:
                    setattr(existing, field, self._safe_str(ticket.get(field)))
                existing.tags = ticket.get("tags", [])
                existing.solved_at = self._safe_datetime(ticket.get("solved_at"))
                existing.first_reply_minutes = self._safe_int(ticket.get("first_reply_minutes"))
                existing.full_resolution_minutes = self._safe_int(ticket.get("full_resolution_minutes"))
                existing.agent_wait_minutes = self._safe_int(ticket.get("agent_wait_minutes"))
                existing.requester_wait_minutes = self._safe_int(ticket.get("requester_wait_minutes"))
                existing.raw_data = ticket.get("raw_data", {})

        await self.db.flush()

        # Upsert hashes
        all_tickets = new_tickets + updated_tickets
        for ticket in all_tickets:
            stmt = select(TicketHash).where(TicketHash.ticket_id == ticket["id"])
            result = await self.db.execute(stmt)
            existing_hash = result.scalar_one_or_none()
            if existing_hash:
                existing_hash.row_hash = ticket["row_hash"]
                existing_hash.embedding_model = embedding_model
                existing_hash.indexed_at = datetime.utcnow()
            else:
                th = TicketHash(
                    ticket_id=ticket["id"],
                    row_hash=ticket["row_hash"],
                    embedding_model=embedding_model,
                    chunk_count=0,
                )
                self.db.add(th)

        await self.db.commit()
        logger.info("PostgreSQL upsert complete")
