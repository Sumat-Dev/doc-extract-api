from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


# All fields required (nullable where the document may lack them): optional fields can be
# skipped by the model when unsure; nullable forces an explicit answer per field.
class LineItem(_Base):
    description: str
    quantity: Optional[float]
    unit_price: Optional[float]
    total: Optional[float]


class Receipt(_Base):
    merchant_name: str
    date: Optional[str]  # ISO 8601 (YYYY-MM-DD)
    currency: Optional[str]  # ISO 4217
    line_items: List[LineItem]
    subtotal: Optional[float]
    tax: Optional[float]
    total: float


class Contract(_Base):
    title: str
    parties: List[str]
    effective_date: Optional[str]  # ISO 8601
    end_date: Optional[str]  # ISO 8601
    governing_law: Optional[str]
    payment_terms: Optional[str]
    termination_clause: Optional[str]
    summary: str


class Job(_Base):
    company: str
    title: str
    start_date: Optional[str]
    end_date: Optional[str]


class Education(_Base):
    institution: str
    degree: Optional[str]
    end_date: Optional[str]


class Resume(_Base):
    full_name: str
    email: Optional[str]
    phone: Optional[str]
    location: Optional[str]
    skills: List[str]
    experience: List[Job]
    education: List[Education]


# Bump the version string when a schema changes: it invalidates cached results.
SCHEMAS = {"receipt": (Receipt, "v1"), "contract": (Contract, "v1"), "resume": (Resume, "v1")}
