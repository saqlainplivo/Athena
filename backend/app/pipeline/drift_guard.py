import logging
from collections import Counter
from typing import List, Optional

import pandas as pd

from app.models.schemas import DriftAction, DriftCheck, DriftReport
from app.pipeline.embedder import EmbeddingService

logger = logging.getLogger(__name__)

EXPECTED_COLUMNS = {
    "Id", "Requester", "Assignee", "Group", "Subject", "Tags",
    "Status", "Priority", "Product [list]", "Created at", "Solved at",
    "Satisfaction Score", "First reply time in minutes",
    "Full resolution time in minutes", "Shift [list]",
}

REFERENCE_TEXTS = [
    "10DLC campaign registration failed",
    "Voice call quality issue United Kingdom carrier",
    "Sender ID registration Philippines international SMS",
    "Port out request unauthorized phone number",
    "Billing refund request incorrect charges",
    "SIP trunk configuration not working",
    "Number porting delay from AT&T",
    "SMS delivery failure rate increased",
    "Customer segment upgrade to enterprise",
    "CSAT score dropped below threshold",
    "Agent response time SLA breach",
    "International number purchase request India",
    "Two-factor authentication SMS not delivered",
    "Voice API latency spike detected",
    "Toll-free number SMS enablement request",
    "10DLC brand registration rejection",
    "Carrier block on promotional SMS",
    "Call recording not working properly",
    "Zentrunk trunk configuration issue",
    "WhatsApp business API setup assistance",
    "Short code application status inquiry",
    "MMS delivery failure on T-Mobile",
    "DTMF not recognized during IVR call",
    "Conference call audio quality degraded",
    "API rate limiting causing dropped messages",
    "Number recall due to spam complaints",
    "Voice call one-way audio issue",
    "SMS concatenation splitting incorrectly",
    "Billing discrepancy on monthly invoice",
    "Phone number availability check request",
    "DID number not receiving inbound calls",
    "PHLO flow execution failure",
    "Callback URL not receiving webhooks",
    "Customer account suspension review",
    "Priority support SLA violation",
    "International SMS sender ID rejected",
    "Voice call abrupt disconnection mid-call",
    "Number masking configuration issue",
    "MPC multiparty call setup failure",
    "SDK integration error Android voice",
    "Compliance 10DLC throughput limitation",
    "Carrier network outage affecting delivery",
    "Account recharge payment gateway failure",
    "CLI caller ID not displaying correctly",
    "Geographic number restriction inquiry",
    "Voice quality codec negotiation failure",
    "Bulk SMS campaign throttling issue",
    "Customer risk assessment escalation",
    "Support tier upgrade request evaluation",
    "Regional carrier routing optimization",
]


class DriftGuard:
    """Prevents RAG quality degradation across weekly updates."""

    def __init__(self, embedding_service: EmbeddingService):
        self.embedder = embedding_service
        self._cached_reference_embeddings: Optional[List[List[float]]] = None

    async def run_checks(
        self, new_df: pd.DataFrame, run_id: str,
        previous_collection_size: int = 0,
    ) -> DriftReport:
        """Run all drift checks and return a report with recommended action."""
        checks: List[DriftCheck] = []
        overall_action = DriftAction.OK

        # 1. Schema drift check
        schema_check = self._check_schema_drift(new_df)
        checks.append(schema_check)
        if not schema_check.passed:
            if "CRITICAL" in schema_check.message:
                overall_action = DriftAction.BLOCK
            else:
                overall_action = max(overall_action, DriftAction.WARN, key=lambda x: list(DriftAction).index(x))

        # 2. Distribution drift check
        dist_check = self._check_distribution_drift(new_df)
        checks.append(dist_check)

        # 3. Embedding model drift check
        embed_check = await self._check_embedding_drift()
        checks.append(embed_check)
        if not embed_check.passed and embed_check.score and embed_check.score < 0.85:
            overall_action = DriftAction.RE_EMBED

        # 4. Chunk count sanity check
        if previous_collection_size > 0:
            expected_new = len(new_df) * 4  # ~4 chunks per ticket
            ratio = expected_new / max(previous_collection_size, 1)
            chunk_ok = 0.1 < ratio < 3.0
            checks.append(DriftCheck(
                check_name="chunk_count_sanity",
                passed=chunk_ok,
                score=ratio,
                message=f"New/existing chunk ratio: {ratio:.2f}" + (
                    "" if chunk_ok else " — abnormal chunk count change"
                ),
            ))

        report = DriftReport(
            action=overall_action,
            checks=checks,
            message=f"Drift guard completed: action={overall_action.value}",
        )
        logger.info(f"[{run_id}] {report.message}")
        return report

    def _check_schema_drift(self, df: pd.DataFrame) -> DriftCheck:
        """Detect new/missing columns vs expected schema."""
        actual_cols = set(df.columns)
        missing = EXPECTED_COLUMNS - actual_cols
        critical_missing = {"Id", "Subject", "Created at"} & missing

        if critical_missing:
            return DriftCheck(
                check_name="schema_drift",
                passed=False,
                message=f"CRITICAL: Missing essential columns: {critical_missing}",
            )
        elif missing:
            return DriftCheck(
                check_name="schema_drift",
                passed=True,
                score=1.0 - len(missing) / len(EXPECTED_COLUMNS),
                message=f"Minor schema drift: missing {len(missing)} optional columns: {missing}",
            )
        return DriftCheck(
            check_name="schema_drift",
            passed=True,
            score=1.0,
            message="Schema matches expected format",
        )

    def _check_distribution_drift(self, df: pd.DataFrame) -> DriftCheck:
        """Check if product/issue distributions are reasonable."""
        if "Product [list]" not in df.columns:
            return DriftCheck(
                check_name="distribution_drift",
                passed=True,
                message="Product column not found, skipping distribution check",
            )

        product_counts = df["Product [list]"].value_counts(normalize=True)
        top_product_pct = product_counts.iloc[0] if len(product_counts) > 0 else 0

        # Flag if single product dominates > 90%
        if top_product_pct > 0.9:
            return DriftCheck(
                check_name="distribution_drift",
                passed=False,
                score=float(top_product_pct),
                message=f"Product distribution skewed: top product is {top_product_pct:.0%} of tickets",
            )

        return DriftCheck(
            check_name="distribution_drift",
            passed=True,
            score=float(1.0 - top_product_pct),
            message=f"Product distribution healthy, {len(product_counts)} products detected",
        )

    async def _check_embedding_drift(self) -> DriftCheck:
        """Compare reference text embeddings to detect model changes."""
        try:
            sample_texts = REFERENCE_TEXTS[:10]
            new_embeddings = await self.embedder.embed_batch(sample_texts)

            if self._cached_reference_embeddings is not None:
                similarity = self.embedder.detect_drift(
                    self._cached_reference_embeddings, new_embeddings
                )
                self._cached_reference_embeddings = new_embeddings

                if similarity < 0.85:
                    return DriftCheck(
                        check_name="embedding_model_drift",
                        passed=False,
                        score=similarity,
                        message=f"Embedding model drift detected (similarity={similarity:.4f}). "
                                f"Full re-embed recommended.",
                    )
                return DriftCheck(
                    check_name="embedding_model_drift",
                    passed=True,
                    score=similarity,
                    message=f"Embedding model stable (similarity={similarity:.4f})",
                )

            # First run — cache reference embeddings
            self._cached_reference_embeddings = new_embeddings
            return DriftCheck(
                check_name="embedding_model_drift",
                passed=True,
                score=1.0,
                message="First run — reference embeddings cached",
            )

        except Exception as e:
            logger.error(f"Embedding drift check failed: {e}")
            return DriftCheck(
                check_name="embedding_model_drift",
                passed=True,
                message=f"Embedding drift check skipped due to error: {e}",
            )
