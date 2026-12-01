from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import Connection

from app.common.dependencies import date_range_filters
from app.common.schemas import DateRangeFilters
from app.core.database import get_connection
from app.modules.pharmacy.repository import get_herbal_medicines
from app.modules.pharmacy.schemas import HerbalMedicinesResponse

router = APIRouter(prefix="/reports/pharmacy", tags=["Pharmacy"])


@router.get(
    "/herbal-medicines",
    response_model=HerbalMedicinesResponse,
    summary="Get herbal medicine dispensing report",
    description=(
        "Aggregate the configured 35 herbal medicine codes by drug and prescriber category. "
        "Filter by visit date across all departments, including start_date and excluding end_date. "
        "Thai medicine prescriber codes take priority over nurse positions and physician licenses. "
        "Overall totals include unclassified prescribers; category totals may be smaller."
    ),
)
def herbal_medicines(
    filters: Annotated[DateRangeFilters, Depends(date_range_filters)],
    connection: Annotated[Connection, Depends(get_connection)],
) -> HerbalMedicinesResponse:
    data = get_herbal_medicines(connection, filters)
    return HerbalMedicinesResponse(filters=filters, row_count=len(data), data=data)
