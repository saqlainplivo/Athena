import logging
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import Ticket

logger = logging.getLogger(__name__)


class AnalyticsService:
    """Precomputed analytics from PostgreSQL."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_total_tickets(self, product: Optional[str] = None) -> int:
        stmt = select(func.count(Ticket.id))
        if product:
            stmt = stmt.where(Ticket.product == product)
        result = await self.db.execute(stmt)
        return result.scalar() or 0

    async def get_products_list(self):
        stmt = select(Ticket.product).where(
            Ticket.product.isnot(None)
        ).distinct().order_by(Ticket.product)
        result = await self.db.execute(stmt)
        return [r[0] for r in result.fetchall()]

    async def get_assignees_list(self):
        stmt = select(Ticket.assignee).where(
            Ticket.assignee.isnot(None)
        ).distinct().order_by(Ticket.assignee)
        result = await self.db.execute(stmt)
        return [r[0] for r in result.fetchall()]

    async def get_shifts_list(self):
        stmt = select(Ticket.shift).where(
            Ticket.shift.isnot(None)
        ).distinct().order_by(Ticket.shift)
        result = await self.db.execute(stmt)
        return [r[0] for r in result.fetchall()]
