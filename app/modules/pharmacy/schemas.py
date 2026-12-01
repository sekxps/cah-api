from decimal import Decimal

from pydantic import BaseModel, Field

from app.common.schemas import DateRangeFilters


class HerbalMedicineRow(BaseModel):
    drug_code: str
    drug_name: str | None
    dispensing_count: int = Field(description="Number of dispensing rows, not prescriptions.")
    visit_count: int
    total_quantity: Decimal
    average_unit_price: Decimal | None = Field(
        description="Unweighted average of non-null row unit prices, rounded to two decimals."
    )
    total_amount: Decimal
    physician_dispensing_count: int
    physician_quantity: Decimal
    nurse_dispensing_count: int
    nurse_quantity: Decimal
    thai_medicine_dispensing_count: int
    thai_medicine_quantity: Decimal


class HerbalMedicinesResponse(BaseModel):
    filters: DateRangeFilters
    row_count: int
    data: list[HerbalMedicineRow]
