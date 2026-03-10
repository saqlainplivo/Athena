import logging
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, case, text, extract
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.models.database import Ticket
from app.services.cache_service import CacheService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def _apply_filters(stmt, product=None, date_from=None, date_to=None, assignee=None):
    if product:
        stmt = stmt.where(Ticket.product == product)
    if date_from:
        stmt = stmt.where(Ticket.created_at >= date_from)
    if date_to:
        stmt = stmt.where(Ticket.created_at <= date_to)
    if assignee:
        stmt = stmt.where(Ticket.assignee == assignee)
    return stmt


@router.get("/overview")
async def overview(
    product: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    assignee: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """KPIs: total tickets, avg resolution, CSAT %, open count."""
    base = select(
        func.count(Ticket.id).label("total"),
        func.avg(Ticket.full_resolution_minutes).label("avg_resolution_minutes"),
        func.avg(Ticket.first_reply_minutes).label("avg_first_reply_minutes"),
    )
    base = _apply_filters(base, product, date_from, date_to, assignee)
    result = await db.execute(base)
    row = result.one()

    # CSAT count
    csat_stmt = select(func.count(Ticket.id)).where(
        Ticket.satisfaction.in_(["Good", "Offered"])
    )
    csat_stmt = _apply_filters(csat_stmt, product, date_from, date_to, assignee)
    csat_result = await db.execute(csat_stmt)
    csat_count = csat_result.scalar() or 0

    # Open tickets
    open_stmt = select(func.count(Ticket.id)).where(
        Ticket.status.in_(["Open", "Pending", "Hold", "New"])
    )
    open_stmt = _apply_filters(open_stmt, product, date_from, date_to, assignee)
    open_result = await db.execute(open_stmt)
    open_count = open_result.scalar() or 0

    total = row.total or 0
    avg_res = round(float(row.avg_resolution_minutes or 0) / 60, 1)
    avg_fr = round(float(row.avg_first_reply_minutes or 0) / 60, 1)
    csat_pct = round((csat_count / total * 100), 1) if total > 0 else 0

    return {
        "total_tickets": total,
        "avg_resolution_hours": avg_res,
        "avg_first_reply_hours": avg_fr,
        "csat_percentage": csat_pct,
        "open_tickets": open_count,
    }


@router.get("/product-breakdown")
async def product_breakdown(
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Tickets by product."""
    stmt = select(
        Ticket.product,
        func.count(Ticket.id).label("count"),
    ).where(Ticket.product.isnot(None)).group_by(Ticket.product).order_by(func.count(Ticket.id).desc())
    stmt = _apply_filters(stmt, date_from=date_from, date_to=date_to)
    result = await db.execute(stmt)
    return [{"product": r.product, "count": r.count} for r in result.fetchall()]


@router.get("/issue-types")
async def issue_types(
    product: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Top issue types with counts."""
    stmt = select(
        Ticket.issue_type,
        func.count(Ticket.id).label("count"),
    ).where(Ticket.issue_type.isnot(None)).group_by(Ticket.issue_type).order_by(func.count(Ticket.id).desc()).limit(20)
    stmt = _apply_filters(stmt, product, date_from, date_to)
    result = await db.execute(stmt)
    return [{"issue_type": r.issue_type, "count": r.count} for r in result.fetchall()]


@router.get("/agent-performance")
async def agent_performance(
    product: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Per-agent: ticket count, avg resolution, CSAT."""
    stmt = select(
        Ticket.assignee,
        func.count(Ticket.id).label("count"),
        func.avg(Ticket.full_resolution_minutes).label("avg_resolution"),
        func.sum(case((Ticket.satisfaction == "Good", 1), else_=0)).label("good_csat"),
    ).where(Ticket.assignee.isnot(None)).group_by(Ticket.assignee).order_by(func.count(Ticket.id).desc()).limit(30)
    stmt = _apply_filters(stmt, product, date_from, date_to)
    result = await db.execute(stmt)

    agents = []
    for r in result.fetchall():
        agents.append({
            "assignee": r.assignee,
            "ticket_count": r.count,
            "avg_resolution_hours": round(float(r.avg_resolution or 0) / 60, 1),
            "csat_good_count": int(r.good_csat or 0),
            "csat_percentage": round((int(r.good_csat or 0) / r.count * 100), 1) if r.count > 0 else 0,
        })
    return agents


@router.get("/time-series")
async def time_series(
    product: Optional[str] = None,
    assignee: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Monthly ticket volume trend."""
    stmt = select(
        func.to_char(Ticket.created_at, 'YYYY-MM').label("month"),
        func.count(Ticket.id).label("count"),
        func.avg(Ticket.full_resolution_minutes).label("avg_resolution"),
    ).where(Ticket.created_at.isnot(None)).group_by(
        func.to_char(Ticket.created_at, 'YYYY-MM')
    ).order_by(text("month"))
    stmt = _apply_filters(stmt, product, assignee=assignee)
    result = await db.execute(stmt)

    return [
        {
            "month": r.month,
            "count": r.count,
            "avg_resolution_hours": round(float(r.avg_resolution or 0) / 60, 1),
        }
        for r in result.fetchall()
    ]


@router.get("/shift-distribution")
async def shift_distribution(
    product: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """By shift/region."""
    stmt = select(
        Ticket.shift,
        func.count(Ticket.id).label("count"),
    ).where(Ticket.shift.isnot(None)).group_by(Ticket.shift).order_by(func.count(Ticket.id).desc())
    stmt = _apply_filters(stmt, product, date_from, date_to)
    result = await db.execute(stmt)
    return [{"shift": r.shift, "count": r.count} for r in result.fetchall()]


@router.get("/tier-breakdown")
async def tier_breakdown(
    product: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """By support tier."""
    stmt = select(
        Ticket.support_tier,
        func.count(Ticket.id).label("count"),
    ).where(Ticket.support_tier.isnot(None)).group_by(Ticket.support_tier).order_by(func.count(Ticket.id).desc())
    stmt = _apply_filters(stmt, product, date_from, date_to)
    result = await db.execute(stmt)
    return [{"tier": r.support_tier, "count": r.count} for r in result.fetchall()]


@router.get("/resolution-buckets")
async def resolution_buckets(
    product: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Resolution time histogram buckets."""
    stmt = select(
        case(
            (Ticket.full_resolution_minutes < 60, "< 1h"),
            (Ticket.full_resolution_minutes < 240, "1-4h"),
            (Ticket.full_resolution_minutes < 480, "4-8h"),
            (Ticket.full_resolution_minutes < 1440, "8-24h"),
            (Ticket.full_resolution_minutes < 4320, "1-3d"),
            (Ticket.full_resolution_minutes < 10080, "3-7d"),
            else_="> 7d",
        ).label("bucket"),
        func.count(Ticket.id).label("count"),
    ).where(Ticket.full_resolution_minutes.isnot(None)).group_by("bucket")
    stmt = _apply_filters(stmt, product, date_from, date_to)
    result = await db.execute(stmt)

    order = ["< 1h", "1-4h", "4-8h", "8-24h", "1-3d", "3-7d", "> 7d"]
    raw = {r.bucket: r.count for r in result.fetchall()}
    return [{"bucket": b, "count": raw.get(b, 0)} for b in order]


@router.get("/satisfaction")
async def satisfaction(
    product: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """CSAT distribution."""
    stmt = select(
        Ticket.satisfaction,
        func.count(Ticket.id).label("count"),
    ).where(Ticket.satisfaction.isnot(None)).group_by(Ticket.satisfaction).order_by(func.count(Ticket.id).desc())
    stmt = _apply_filters(stmt, product, date_from, date_to)
    result = await db.execute(stmt)
    return [{"satisfaction": r.satisfaction, "count": r.count} for r in result.fetchall()]


@router.get("/recent-tickets")
async def recent_tickets(
    product: Optional[str] = None,
    assignee: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    limit: int = Query(default=50, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Last N tickets for table view."""
    stmt = select(
        Ticket.id, Ticket.subject, Ticket.product, Ticket.assignee,
        Ticket.status, Ticket.priority, Ticket.issue_type, Ticket.shift,
        Ticket.satisfaction, Ticket.created_at, Ticket.full_resolution_minutes,
        Ticket.organization,
    ).order_by(Ticket.created_at.desc()).limit(limit)
    stmt = _apply_filters(stmt, product, date_from, date_to, assignee)
    result = await db.execute(stmt)

    tickets = []
    for r in result.fetchall():
        tickets.append({
            "id": r.id,
            "subject": r.subject or "",
            "product": r.product or "",
            "assignee": r.assignee or "",
            "status": r.status or "",
            "priority": r.priority or "",
            "issue_type": r.issue_type or "",
            "shift": r.shift or "",
            "satisfaction": r.satisfaction or "",
            "created_at": r.created_at.isoformat() if r.created_at else "",
            "resolution_hours": round(float(r.full_resolution_minutes or 0) / 60, 1),
            "organization": r.organization or "",
        })
    return tickets
