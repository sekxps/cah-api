from datetime import date
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DateRangeFilters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    start_date: date = Field(description="Inclusive start date, in Gregorian YYYY-MM-DD format.")
    end_date: date = Field(description="Exclusive end date, in Gregorian YYYY-MM-DD format.")

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date (exclusive end)")
        return self


class ReportFilters(DateRangeFilters):
    main_dep: str = Field(
        min_length=1,
        max_length=20,
        description="Department code, preserving leading zeros (e.g. 001).",
    )
