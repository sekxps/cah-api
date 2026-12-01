from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import Connection

from app.common.dependencies import report_filters
from app.common.schemas import ReportFilters
from app.core.database import get_connection
from app.modules.thai_medicine import repository
from app.modules.thai_medicine.schemas import DetailsResponse, SummaryResponse

router = APIRouter(prefix="/reports/thai-medicine", tags=["Thai Traditional Medicine"])

Filters = Annotated[ReportFilters, Depends(report_filters)]
Database = Annotated[Connection, Depends(get_connection)]


@router.get("/summary", response_model=SummaryResponse, summary="Get procedure summary")
def summary(filters: Filters, connection: Database) -> SummaryResponse:
    return SummaryResponse(filters=filters, data=repository.get_summary(connection, filters))


@router.get(
    "/details",
    response_model=DetailsResponse,
    summary="Get revenue allocation details",
    description=(
        "Group procedures and allocated revenue by provider, procedure, organ, billing code, "
        "and coverage. Allocation weights remain shared across all organs within each visit "
        "and billing code."
    ),
)
def details(filters: Filters, connection: Database) -> DetailsResponse:
    data = repository.get_details(connection, filters)
    return DetailsResponse(filters=filters, row_count=len(data), data=data)
