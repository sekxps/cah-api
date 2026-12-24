from typing import Annotated

from fastapi import HTTPException, Query, Request

from app.common.schemas import DateRangeFilters, ReportFilters


def validate_report_range(request: Request, filters: DateRangeFilters) -> None:
    validate_report_days(request, (filters.end_date - filters.start_date).days)


def validate_report_days(request: Request, days: int) -> None:
    if days > request.app.state.settings.max_report_days:
        raise HTTPException(
            status_code=422,
            detail=f"Date range must not exceed {request.app.state.settings.max_report_days} days",
        )


def report_filters(request: Request, filters: Annotated[ReportFilters, Query()]) -> ReportFilters:
    validate_report_range(request, filters)
    return filters


def date_range_filters(
    request: Request, filters: Annotated[DateRangeFilters, Query()]
) -> DateRangeFilters:
    validate_report_range(request, filters)
    return filters
