from datetime import date
from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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


class ThaiMedicineFilters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    start_date: date = Field(description="Inclusive start date in Gregorian YYYY-MM-DD format.")
    end_date: date = Field(description="Inclusive end date in Gregorian YYYY-MM-DD format.")
    main_dep: str | None = Field(
        default=None, max_length=20, description="Department code. Omit to include all departments."
    )

    @field_validator("main_dep")
    @classmethod
    def normalize_department(cls, value: str | None) -> str | None:
        return value or None

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class CopayFilters(ThaiMedicineFilters):
    scope: Literal["thai_items", "all_services"] = Field(
        default="thai_items",
        description="Select visits with a Thai procedure or visits from all eligible services.",
    )


class SummaryV2Data(SummaryData):
    total_services: int
    total_minutes: int
    all_services: int
    all_visits: int
    all_patients: int
    all_procedures: int
    all_base_value: Decimal
    all_minutes: int
    services_without_operation: int
    unmatched_services: int
    excluded_procedures: int


class SummaryV2Response(BaseModel):
    filters: ThaiMedicineFilters
    data: SummaryV2Data


class DetailV2Row(BaseModel):
    provider_id: int | None
    provider_name: str | None
    operation_id: int
    operation_name: str | None
    billing_icode: str | None
    pttype: str | None
    pttype_name: str | None
    operation_count: int
    visit_count: int
    patient_count: int
    total_minutes: int
    base_value: Decimal
    allocated_revenue: Decimal
    issue_count: int


class DetailsV2Response(BaseModel):
    filters: ThaiMedicineFilters
    row_count: int
    data: list[DetailV2Row]


class CopayTotals(BaseModel):
    patient_count: int
    visit_count: int
    fee_qty: Decimal
    fee_amount: Decimal
    avg_fee_per_visit: Decimal | None
    no_fee_visits: int
    zero_fee_visits: int
    negative_fee_visits: int
    unresolved_hn_visits: int


class CopayRow(CopayTotals):
    right_group: Literal["UC", "SSS"]
    payment_group: Literal["positive", "non_positive"]


class CopayResponse(BaseModel):
    filters: CopayFilters
    row_count: int
    summary: CopayTotals
    data: list[CopayRow]


class ExcludedItemRow(BaseModel):
    operation_id: int | None
    type_id: int | None
    operation_name: str | None
    operation_count: int
    visit_count: int
    base_value: Decimal


class ExcludedItemsResponse(BaseModel):
    filters: ThaiMedicineFilters
    row_count: int
    data: list[ExcludedItemRow]
