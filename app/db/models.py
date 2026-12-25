from pydantic import BaseModel, Field
from datetime import datetime, timezone
from typing import List, Optional

class Reference(BaseModel):
    title: str
    url: str
    domain: Optional[str] = None
    topic: Optional[str] = None

class ClauseReport(BaseModel):
    scanned_clause: str = Field(..., description="The raw clause string captured from the scan.")
    risk_level: str = Field(..., description="Evaluated risk metric: GREEN, YELLOW, or RED.")
    explanation: str = Field(..., description="Analytical breakdown of risks in the clause wording.")
    suggested_revision: str = Field(..., description="Optimized, safe alternative clause text.")
    similarity_score: Optional[float] = Field(None, description="Cosine similarity score vs. safe baseline (0.0–1.0).")
    # Added for document-specific analysis (optional so older saved reports still load)
    issue_title: Optional[str] = None
    problematic_text: Optional[str] = None
    who_it_favours: Optional[str] = None
    practical_impact: Optional[str] = None
    favours: Optional[str] = None   # party_a / party_b / balanced
    references: List[Reference] = Field(default_factory=list)

class ReportSummary(BaseModel):
    """One line of a user's History list (the full report is fetched when opened)."""
    id: Optional[str] = Field(None, alias="_id")
    filename: str
    uploaded_at: str
    overall_status: str
    doc_type_label: Optional[str] = None
    clause_count: int = 0
    red: int = 0
    yellow: int = 0
    green: int = 0

    class Config:
        populate_by_name = True


class ContractReportDocument(BaseModel):
    id: Optional[str] = Field(None, alias="_id", description="Report ID (random hex string).")
    filename: str
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    overall_status: str  # "COMPLIANT" or "RISKY (RED FLAGS)"
    clauses_analyzed: List[ClauseReport]
    # Document profile (optional so older saved reports still load)
    doc_type: Optional[str] = None
    doc_type_label: Optional[str] = None
    parties: List[str] = Field(default_factory=list)
    party_a: Optional[str] = None
    party_b: Optional[str] = None
    reviewing_as: Optional[str] = None
    governing_law: Optional[str] = None
    summary: Optional[str] = None
    key_terms: List[str] = Field(default_factory=list)
    missing_protections: List[str] = Field(default_factory=list)
    brief_summary: Optional[str] = None
    at_a_glance: List[str] = Field(default_factory=list)

    class Config:
        populate_by_name = True
        json_encoders = {datetime: lambda v: v.isoformat()}
