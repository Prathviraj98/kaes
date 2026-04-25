"""
Pydantic Output Schemas for KAES
=================================
All AI model outputs are validated against these schemas.
RetryOutputParser re-queries the model if JSON is malformed.
"""
from typing import Optional, Dict, List
from pydantic import BaseModel, Field, field_validator


class StudentInfoSchema(BaseModel):
    """Structured student information extracted from the front page."""
    name: Optional[str] = None
    usn: Optional[str] = None
    question_paper_number: Optional[str] = None
    roll_number: Optional[str] = None
    college_name: Optional[str] = None
    college_code: Optional[str] = None
    subject_name: Optional[str] = None
    subject_code: Optional[str] = None
    date: Optional[str] = None
    exam_time: Optional[str] = None

    @field_validator('*', mode='before')
    @classmethod
    def clean_nulls(cls, v):
        """Convert 'null', 'NULL', 'N/A', 'none', '' to None."""
        if isinstance(v, str) and v.strip().lower() in ('null', 'n/a', 'none', 'nil', ''):
            return None
        return v


class AnswerExtractionSchema(BaseModel):
    """Mapping of question number → student answer text."""
    answers: Dict[int, str] = Field(default_factory=dict)

    @field_validator('answers', mode='before')
    @classmethod
    def coerce_keys(cls, v):
        """Accept string keys from LLM output ('1' → 1)."""
        if isinstance(v, dict):
            return {int(k): str(val) for k, val in v.items()}
        return v


class ScoringResultSchema(BaseModel):
    """Structure LLM scoring result — guaranteed schema compliance."""
    reasoning: str = ''
    marks_awarded: float = 0.0
    percentage: float = 0.0
    feedback: str = ''
    key_concepts_matched: List[str] = Field(default_factory=list)
    key_concepts_missing: List[str] = Field(default_factory=list)

    @field_validator('marks_awarded', 'percentage', mode='before')
    @classmethod
    def to_float(cls, v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0

    @field_validator('key_concepts_matched', 'key_concepts_missing', mode='before')
    @classmethod
    def ensure_list(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            # Sometimes LLMs return comma-separated strings
            return [x.strip() for x in v.split(',') if x.strip()]
        return list(v)
