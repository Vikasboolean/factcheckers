from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


FactStatus = Literal["verified", "inaccurate", "false"]


class Claim(BaseModel):
    text: str
    claim_type: str = Field(default="statistic")
    page: Optional[int] = None


class Evidence(BaseModel):
    title: str
    url: str
    snippet: str


class CheckedClaim(BaseModel):
    claim: str
    status: FactStatus
    confidence: float = Field(ge=0, le=1)
    corrected_fact: Optional[str] = None
    explanation: str
    evidence: List[Evidence] = []


class FactCheckReport(BaseModel):
    file_name: str
    page_count: int
    total_claims: int
    summary: Dict[str, int]
    claims: List[CheckedClaim]
