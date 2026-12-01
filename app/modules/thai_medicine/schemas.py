from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.common.schemas import ReportFilters


class SummaryData(BaseModel):
    total_procedures: int
    total_visits: int
    total_patients: int
    base_value: Decimal


class SummaryResponse(BaseModel):
    filters: ReportFilters
    data: SummaryData


class DetailRow(BaseModel):
    provider_id: int
    provider_name: str
    operation_id: int
    operation_name: str
    organ_id: int | None = Field(description="Source organ ID; zero and null remain distinct.")
    organ_name: str
    billing_icode: str
    pttype: str
    pttype_name: str
    procedure_count: int
    visit_count: int
    patient_count: int
    base_value: Decimal
    allocated_revenue: Decimal
    issue_count: int
    allocation_status: Literal["allocated", "requires_review"]


class DetailsResponse(BaseModel):
    filters: ReportFilters
    row_count: int
    data: list[DetailRow]
