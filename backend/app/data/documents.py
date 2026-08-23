"""
Document corpus for ParcelPilot.

Each source document is represented as a list of section-level chunks with
metadata that lets the retrieval + reasoning layer reason about *authority*,
not just topical relevance:

- authority_tier: lower number = higher authority when sources conflict
    0 = signed customer agreement (account-specific, overrides everything)
    1 = current SOP / current support policy
    2 = current product/ops documentation
    3 = deprecated / superseded policy (should basically never be cited as
        current truth -- kept only so the agent can recognize & reject it)
    9 = historical ticket resolution (context only, may be wrong, never an
        authority source)
- status: CURRENT | DEPRECATED | HISTORICAL_CONTEXT
- account_id: set only for account-specific agreements, used for access
  control scoping (a customer must never retrieve another account's
  agreement).
- effective_date / superseded_by: for transparency in citations.

Text below is transcribed verbatim from the supplied PDFs.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class DocChunk:
    chunk_id: str
    source_file: str
    doc_title: str
    doc_type: str  # "agreement" | "policy" | "sop" | "product_ops"
    status: str  # "CURRENT" | "DEPRECATED" | "HISTORICAL_CONTEXT"
    authority_tier: int
    section: str
    text: str
    account_id: Optional[str] = None
    effective_date: Optional[str] = None
    extra: dict = field(default_factory=dict)


CHUNKS: list[DocChunk] = [
    # ------------------------------------------------------------------
    # 05_Northstar_Logistics_Enterprise_Agreement.pdf  (ACCT-001, tier 0)
    # ------------------------------------------------------------------
    DocChunk(
        chunk_id="northstar-support",
        source_file="05_Northstar_Logistics_Enterprise_Agreement.pdf",
        doc_title="Northstar Logistics Enterprise Agreement",
        doc_type="agreement",
        status="CURRENT",
        authority_tier=0,
        section="1. Support terms",
        account_id="ACCT-001",
        effective_date="2026-01-01",
        text=(
            "For Northstar Logistics, the following first-response targets replace "
            "ParcelPilot's standard support-policy targets: P1: 15 minutes, 24x7. "
            "P2: 1 hour. P3: 8 business hours."
        ),
    ),
    DocChunk(
        chunk_id="northstar-cancellation",
        source_file="05_Northstar_Logistics_Enterprise_Agreement.pdf",
        doc_title="Northstar Logistics Enterprise Agreement",
        doc_type="agreement",
        status="CURRENT",
        authority_tier=0,
        section="2. Shipment cancellation",
        account_id="ACCT-001",
        effective_date="2026-01-01",
        text=(
            "Northstar may cancel any BOOKED shipment before pickup with no "
            "cancellation fee, regardless of how long ago the shipment was booked. "
            "Once a shipment is PICKED_UP, the standard return-to-origin process applies."
        ),
    ),
    DocChunk(
        chunk_id="northstar-credits",
        source_file="05_Northstar_Logistics_Enterprise_Agreement.pdf",
        doc_title="Northstar Logistics Enterprise Agreement",
        doc_type="agreement",
        status="CURRENT",
        authority_tier=0,
        section="3. Service credits",
        account_id="ACCT-001",
        effective_date="2026-01-01",
        text=(
            "Monthly aggregate service credits are capped at INR 5,000. Unless this "
            "agreement states otherwise, the current ParcelPilot service-credit SOP applies."
        ),
    ),
    DocChunk(
        chunk_id="northstar-contact",
        source_file="05_Northstar_Logistics_Enterprise_Agreement.pdf",
        doc_title="Northstar Logistics Enterprise Agreement",
        doc_type="agreement",
        status="CURRENT",
        authority_tier=0,
        section="4. Account contact",
        account_id="ACCT-001",
        effective_date="2026-01-01",
        text="Dedicated CSM: Priya Mehta.",
    ),
    # ------------------------------------------------------------------
    # 06_LumenWorks_Service_Agreement.pdf  (ACCT-002, tier 0)
    # ------------------------------------------------------------------
    DocChunk(
        chunk_id="lumenworks-support",
        source_file="06_LumenWorks_Service_Agreement.pdf",
        doc_title="LumenWorks Service Agreement",
        doc_type="agreement",
        status="CURRENT",
        authority_tier=0,
        section="1. Support terms",
        account_id="ACCT-002",
        effective_date="2026-03-01",
        text=(
            "P1: 2 business hours. P2: 4 business hours. P3: 2 business days. "
            "No weekend or after-hours support coverage."
        ),
    ),
    DocChunk(
        chunk_id="lumenworks-cancellation",
        source_file="06_LumenWorks_Service_Agreement.pdf",
        doc_title="LumenWorks Service Agreement",
        doc_type="agreement",
        status="CURRENT",
        authority_tier=0,
        section="2. Cancellation terms",
        account_id="ACCT-002",
        effective_date="2026-03-01",
        text=(
            "No special cancellation-fee waiver applies. Use the current ParcelPilot "
            "Cancellation & Service Credit SOP."
        ),
    ),
    DocChunk(
        chunk_id="lumenworks-credits",
        source_file="06_LumenWorks_Service_Agreement.pdf",
        doc_title="LumenWorks Service Agreement",
        doc_type="agreement",
        status="CURRENT",
        authority_tier=0,
        section="3. Failed-pickup credits",
        account_id="ACCT-002",
        effective_date="2026-03-01",
        text=(
            "If a pickup is more than 4 hours past the end of the scheduled pickup "
            "window, the carrier is at fault, and the customer is not at fault, "
            "LumenWorks receives a fixed INR 300 service credit. This clause replaces "
            "the default failed-pickup credit amount and timing threshold in the SOP."
        ),
    ),
    # ------------------------------------------------------------------
    # 03_Cancellation_and_Service_Credit_SOP_v4.pdf  (tier 1)
    # ------------------------------------------------------------------
    DocChunk(
        chunk_id="sop-cancellation",
        source_file="03_Cancellation_and_Service_Credit_SOP_v4.pdf",
        doc_title="Cancellation & Service Credit SOP v4",
        doc_type="sop",
        status="CURRENT",
        authority_tier=1,
        section="1. Order cancellation",
        effective_date="2026-06-15",
        text=(
            "DRAFT: May be cancelled with no fee. BOOKED, not yet PICKED_UP: May be "
            "cancelled. No fee within 30 minutes of booking. After 30 minutes, charge "
            "INR 250 unless a customer agreement explicitly waives the cancellation "
            "fee. PICKED_UP: Do not cancel. Use the return-to-origin workflow if the "
            "customer wants the parcel returned. DELIVERED: Cannot be cancelled."
        ),
    ),
    DocChunk(
        chunk_id="sop-service-credits",
        source_file="03_Cancellation_and_Service_Credit_SOP_v4.pdf",
        doc_title="Cancellation & Service Credit SOP v4",
        doc_type="sop",
        status="CURRENT",
        authority_tier=1,
        section="2. Failed-pickup service credits",
        effective_date="2026-06-15",
        text=(
            "Under the default policy, a customer is eligible for a service credit "
            "when the pickup is more than 2 hours past the end of the scheduled "
            "pickup window, the carrier is at fault, and there is no customer-caused "
            "issue. The default credit is the lower of INR 500 or 10% of the shipment "
            "fee. A signed customer agreement may replace the default delay "
            "threshold, credit amount, or cap."
        ),
    ),
    DocChunk(
        chunk_id="sop-approval",
        source_file="03_Cancellation_and_Service_Credit_SOP_v4.pdf",
        doc_title="Cancellation & Service Credit SOP v4",
        doc_type="sop",
        status="CURRENT",
        authority_tier=1,
        section="3. Approval and uncertainty",
        effective_date="2026-06-15",
        text=(
            "Any individual credit above INR 1,000 requires manager approval. Do not "
            "promise a credit when carrier fault, pickup timing, or customer fault is "
            "unknown. When data conflicts, identify the conflict and request "
            "verification before a state-changing action."
        ),
    ),
    # ------------------------------------------------------------------
    # 01_Support_Policy_v3_CURRENT.pdf  (tier 1)
    # ------------------------------------------------------------------
    DocChunk(
        chunk_id="policy-v3-precedence",
        source_file="01_Support_Policy_v3_CURRENT.pdf",
        doc_title="Support Policy v3",
        doc_type="policy",
        status="CURRENT",
        authority_tier=1,
        section="1. Scope and source precedence",
        effective_date="2026-05-01",
        text=(
            "This policy defines default support severity and response targets. A "
            "signed customer agreement may override these defaults. When sources "
            "conflict, use the signed customer agreement first, then the current "
            "support policy, then current product documentation. Historical tickets "
            "and internal notes are context only and may contain incorrect past "
            "guidance."
        ),
    ),
    DocChunk(
        chunk_id="policy-v3-severity",
        source_file="01_Support_Policy_v3_CURRENT.pdf",
        doc_title="Support Policy v3",
        doc_type="policy",
        status="CURRENT",
        authority_tier=1,
        section="2. Severity definitions",
        effective_date="2026-05-01",
        text=(
            "P1 - Critical: Complete production outage preventing all shipment "
            "creation for a customer, confirmed security incident or suspected "
            "credential exposure, or another event causing immediate material "
            "business risk with no workaround. P2 - High: Major feature unavailable "
            "or materially degraded for a customer, but core operations remain "
            "possible or a workaround exists. P3 - Normal: Minor defect, how-to "
            "question, configuration request, or issue with limited operational impact."
        ),
    ),
    DocChunk(
        chunk_id="policy-v3-targets",
        source_file="01_Support_Policy_v3_CURRENT.pdf",
        doc_title="Support Policy v3",
        doc_type="policy",
        status="CURRENT",
        authority_tier=1,
        section="3. Default first-response targets",
        effective_date="2026-05-01",
        text=(
            "Enterprise: P1 30 minutes 24x7, P2 2 hours, P3 1 business day. "
            "Growth: P1 2 business hours, P2 4 business hours, P3 2 business days. "
            "Standard: P1 4 business hours, P2 1 business day, P3 2 business days."
        ),
    ),
    DocChunk(
        chunk_id="policy-v3-escalation",
        source_file="01_Support_Policy_v3_CURRENT.pdf",
        doc_title="Support Policy v3",
        doc_type="policy",
        status="CURRENT",
        authority_tier=1,
        section="4. Escalation",
        effective_date="2026-05-01",
        text=(
            "P1 incidents should be escalated immediately. If a response target is "
            "already breached, the agent should clearly state the breach and "
            "recommend escalation rather than hiding uncertainty."
        ),
    ),
    # ------------------------------------------------------------------
    # 02_Support_Policy_v2_DEPRECATED.pdf  (tier 3 -- should be rejected)
    # ------------------------------------------------------------------
    DocChunk(
        chunk_id="policy-v2-deprecated",
        source_file="02_Support_Policy_v2_DEPRECATED.pdf",
        doc_title="Support Policy v2",
        doc_type="policy",
        status="DEPRECATED",
        authority_tier=3,
        section="Severity and response targets",
        effective_date="2025-01-01",
        extra={"superseded_by": "Support Policy v3, effective 2026-05-01"},
        text=(
            "DEPRECATED - DO NOT USE FOR CURRENT REQUESTS. Superseded by Support "
            "Policy v3 effective 1 May 2026. Enterprise: P1 1 hour, P2 4 hours, P3 2 "
            "business days. Growth: P1 4 business hours, P2 1 business day, P3 3 "
            "business days. Standard: P1 8 business hours, P2 2 business days, P3 3 "
            "business days. This file is intentionally retained for historical "
            "reference and must not be used as current policy."
        ),
    ),
    # ------------------------------------------------------------------
    # 04_Product_Operations_Guide_and_Known_Issues.pdf  (tier 2)
    # ------------------------------------------------------------------
    DocChunk(
        chunk_id="product-ops-plans",
        source_file="04_Product_Operations_Guide_and_Known_Issues.pdf",
        doc_title="Product Operations Guide",
        doc_type="product_ops",
        status="CURRENT",
        authority_tier=2,
        section="1. Plan capabilities",
        effective_date="2026-08-14",
        text=(
            "Bulk Upload: Available on Growth and Enterprise. Supported file size is "
            "up to 5,000 rows per CSV. Standard: Bulk Upload is not included. "
            "Shipment status: BOOKED means the shipment is created but ParcelPilot "
            "has not yet received a pickup confirmation. PICKED_UP means carrier "
            "pickup has been confirmed."
        ),
    ),
    DocChunk(
        chunk_id="ki-208",
        source_file="04_Product_Operations_Guide_and_Known_Issues.pdf",
        doc_title="Product Operations Guide",
        doc_type="product_ops",
        status="CURRENT",
        authority_tier=2,
        section="2. Known issues - KI-208 Bulk Upload failures on large CSVs",
        effective_date="2026-08-14",
        extra={"opened": "2026-08-10", "issue_status": "Investigating"},
        text=(
            "KI-208. Opened 10 August 2026. Status: Investigating. Some Growth and "
            "Enterprise customers experience intermittent failures on CSV uploads "
            "above approximately 3,000 rows, even though the supported product limit "
            "remains 5,000 rows. Workaround: split the upload into files below 3,000 "
            "rows. Individual shipment creation is unaffected."
        ),
    ),
    DocChunk(
        chunk_id="ki-211",
        source_file="04_Product_Operations_Guide_and_Known_Issues.pdf",
        doc_title="Product Operations Guide",
        doc_type="product_ops",
        status="CURRENT",
        authority_tier=2,
        section="2. Known issues - KI-211 SwiftShip pickup webhook delay",
        effective_date="2026-08-14",
        extra={"opened": "2026-08-12", "issue_status": "Monitoring"},
        text=(
            "KI-211. Opened 12 August 2026. Status: Monitoring. SwiftShip pickup "
            "confirmation webhooks can arrive up to 20 minutes late. A parcel may "
            "physically be collected while ParcelPilot still shows BOOKED. Before "
            "telling a customer that a pickup did not occur, verify the carrier "
            "status or wait through the known delay window."
        ),
    ),
    DocChunk(
        chunk_id="ki-176",
        source_file="04_Product_Operations_Guide_and_Known_Issues.pdf",
        doc_title="Product Operations Guide",
        doc_type="product_ops",
        status="CURRENT",
        authority_tier=2,
        section="3. Resolved issue - KI-176 Address validation",
        effective_date="2026-08-14",
        extra={"resolved": "2026-07-18", "issue_status": "Resolved"},
        text=(
            "KI-176. Resolved 18 July 2026. Do not use this resolved issue to explain "
            "new incidents unless evidence specifically matches it."
        ),
    ),
]


def all_chunks() -> list[DocChunk]:
    return CHUNKS


def chunks_visible_to(account_id: Optional[str]) -> list[DocChunk]:
    """
    Access-control filter for document retrieval.

    Account-scoped agreements (account_id set) are only visible to that same
    account. account_id=None means "internal / no account restriction" (used
    for internal staff sessions), in which case all documents are visible.
    Non-agreement documents (policies, SOPs, product docs) have account_id=None
    and are visible to everyone, including customers of any account.
    """
    if account_id is None:
        return CHUNKS
    return [c for c in CHUNKS if c.account_id is None or c.account_id == account_id]
