from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import Connection

from app.core.database import get_connection
from app.modules.reference.repository import get_departments
from app.modules.reference.schemas import DepartmentsResponse

router = APIRouter(prefix="/reference", tags=["Reference Data"])


@router.get("/departments", response_model=DepartmentsResponse, summary="List hospital departments")
def departments(connection: Annotated[Connection, Depends(get_connection)]) -> DepartmentsResponse:
    data = get_departments(connection)
    return DepartmentsResponse(row_count=len(data), data=data)
