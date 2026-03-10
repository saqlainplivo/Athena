import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger, Boolean, Column, DateTime, ForeignKey, Index,
    Integer, String, Text, func
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id = Column(String, unique=True, nullable=False)
    status = Column(String, nullable=False, default="PENDING")
    file_path = Column(String)
    progress_pct = Column(Integer, default=0)
    stats = Column(JSONB)
    error = Column(Text)
    drift_report = Column(JSONB)
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(BigInteger, primary_key=True)
    external_id = Column(String)
    requester = Column(String)
    requester_email = Column(String)
    requester_domain = Column(String)
    assignee = Column(String)
    group_name = Column(String)
    subject = Column(Text)
    tags = Column(ARRAY(String))
    status = Column(String)
    priority = Column(String)
    product = Column(String)
    issue_type = Column(String)
    country = Column(String)
    shift = Column(String)
    segment = Column(String)
    support_tier = Column(String)
    satisfaction = Column(String)
    carrier_ticket = Column(Boolean)
    organization = Column(String)
    risk_status = Column(String)
    revenue_tier = Column(String)
    created_at = Column(DateTime(timezone=True))
    updated_at = Column(DateTime(timezone=True))
    solved_at = Column(DateTime(timezone=True))
    first_reply_minutes = Column(Integer)
    full_resolution_minutes = Column(Integer)
    agent_wait_minutes = Column(Integer)
    requester_wait_minutes = Column(Integer)
    raw_data = Column(JSONB)
    ingested_at = Column(DateTime(timezone=True), server_default=func.now())
    row_hash = Column(String, nullable=False)

    hash_record = relationship("TicketHash", back_populates="ticket", uselist=False)

    __table_args__ = (
        Index("idx_tickets_product", "product"),
        Index("idx_tickets_assignee", "assignee"),
        Index("idx_tickets_created_at", "created_at"),
        Index("idx_tickets_issue_type", "issue_type"),
        Index("idx_tickets_shift", "shift"),
    )


class TicketHash(Base):
    __tablename__ = "ticket_hashes"

    ticket_id = Column(BigInteger, ForeignKey("tickets.id"), primary_key=True)
    row_hash = Column(String, nullable=False)
    embedding_model = Column(String, nullable=False)
    chunk_count = Column(Integer)
    indexed_at = Column(DateTime(timezone=True), server_default=func.now())

    ticket = relationship("Ticket", back_populates="hash_record")
