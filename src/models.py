from typing import Literal
from pydantic import BaseModel, Field


class CodeIssue(BaseModel):
    agent: Literal["dependencies", "technical_debt", "security"]
    category: Literal["architecture", "quality", "security"]
    severity: Literal["low", "medium", "high"]
    file: str
    line: int | None = Field(default=None, ge=1)
    title: str
    evidence: str
    recommendation: str
    rule_id: str | None = None
    confidence: Literal["confirmed", "probable", "to_verify"] = "to_verify"