from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field, PlainSerializer, computed_field

from app.common.schemas import DateRangeFilters

DashboardNumber = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


class Scheme(StrEnum):
    UCS = "UCS"
    OFC = "OFC"
    SSS = "SSS"
    LGO = "LGO"
    PAY = "PAY"
    OTH = "OTH"


class DashboardFilters(DateRangeFilters):
    beds: int = Field(default=120, ge=1, description="Number of beds used to calculate occupancy.")


class DischargeMetrics(BaseModel):
    cases: int
    adj_rw: DashboardNumber
    patient_days: DashboardNumber

    @computed_field
    @property
    def cmi(self) -> DashboardNumber:
        return self.adj_rw / self.cases if self.cases else Decimal(0)

    @computed_field
    @property
    def average_length_of_stay(self) -> DashboardNumber:
        return self.patient_days / self.cases if self.cases else Decimal(0)


class PeriodMetrics(BaseModel):
    calendar_days: int
    totals: DischargeMetrics
    schemes: dict[Scheme, DischargeMetrics]
    bed_occupancy_rate: DashboardNumber


class MonthRow(BaseModel):
    start_date: date
    end_date: date
    stats: PeriodMetrics

    @computed_field
    @property
    def fiscal_year(self) -> int:
        return self.start_date.year + 543 + (self.start_date.month >= 10)

    @computed_field
    @property
    def month(self) -> int:
        return self.start_date.month


class DashboardResponse(BaseModel):
    filters: DashboardFilters
    row_count: int
    summary: PeriodMetrics
    data: list[MonthRow]


class OverLosFilters(DateRangeFilters):
    min_days: DashboardNumber = Field(default=Decimal(0), ge=0, allow_inf_nan=False)


class Stay(BaseModel):
    an: str
    discharge_date: date
    drg: str | None
    ward: str | None
    insurance: str | None
    rw: DashboardNumber | None
    adjrw: DashboardNumber | None
    patient_days: DashboardNumber


class OverLosResponse(BaseModel):
    filters: OverLosFilters
    row_count: int
    data: list[Stay]
