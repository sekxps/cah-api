from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import Connection

from app.common.dependencies import validate_report_range
from app.core.database import get_connection
from app.modules.ipd import repository
from app.modules.ipd.schemas import (
    DashboardFilters,
    DashboardResponse,
    OverLosFilters,
    OverLosResponse,
)

router = APIRouter(prefix="/reports/ipd", tags=["Inpatient Care"])


def dashboard_filters(
    request: Request, filters: Annotated[DashboardFilters, Query()]
) -> DashboardFilters:
    validate_report_range(request, filters)
    return filters


@router.get(
    "/dashboard",
    response_model=DashboardResponse,
    summary="Get inpatient dashboard indicators",
    description=(
        "Get monthly and period totals for discharges, patient days, bed occupancy, "
        "adjusted relative weight and case mix index, including coverage breakdowns."
    ),
)
def dashboard(
    filters: Annotated[DashboardFilters, Depends(dashboard_filters)],
    connection: Annotated[Connection, Depends(get_connection)],
) -> DashboardResponse:
    return repository.get_dashboard(connection, filters)


@router.get("/over-los", summary="Discharges with LOS strictly above min_days")
def over_los(
    request: Request,
    response: Response,
    filters: Annotated[OverLosFilters, Query()],
    connection: Annotated[Connection, Depends(get_connection)],
) -> OverLosResponse:
    validate_report_range(request, filters)
    response.headers["Cache-Control"] = "no-store"
    return repository.get_over_los(connection, filters)
