from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import Connection

from app.common.dependencies import validate_report_days
from app.core.database import get_connection
from app.modules.thai_medicine import repository
from app.modules.thai_medicine.schemas import (
    CopayFilters,
    CopayResponse,
    DetailsV2Response,
    ExcludedItemsResponse,
    SummaryV2Response,
    ThaiMedicineFilters,
)

router = APIRouter(prefix="/reports/thai-medicine", tags=["Thai Traditional Medicine"])


def activity_filters(
    request: Request, filters: Annotated[ThaiMedicineFilters, Query()]
) -> ThaiMedicineFilters:
    validate_report_days(request, (filters.end_date - filters.start_date).days + 1)
    return filters


def copay_filters(request: Request, filters: Annotated[CopayFilters, Query()]) -> CopayFilters:
    validate_report_days(request, (filters.end_date - filters.start_date).days + 1)
    return filters


Filters = Annotated[ThaiMedicineFilters, Depends(activity_filters)]
Database = Annotated[Connection, Depends(get_connection)]


@router.get("/summary", summary="Get Thai procedure and all-service totals")
def summary(filters: Filters, connection: Database) -> SummaryV2Response:
    return repository.get_summary_v2(connection, filters)


@router.get("/details", summary="Get Thai procedure billing allocation")
def details(filters: Filters, connection: Database) -> DetailsV2Response:
    return repository.get_details_v2(connection, filters)


@router.get("/copay", summary="Get copay by coverage and payment group")
def copay(
    filters: Annotated[CopayFilters, Depends(copay_filters)], connection: Database
) -> CopayResponse:
    return repository.get_copay(connection, filters)


@router.get("/excluded-items", summary="List operation items outside the Thai procedure set")
def excluded_items(filters: Filters, connection: Database) -> ExcludedItemsResponse:
    return repository.get_excluded_items(connection, filters)
