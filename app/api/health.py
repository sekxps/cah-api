from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import Connection, text

from app.core.database import get_connection
from app.core.security import require_api_key

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", summary="Check application health")
def health():
    return {"status": "ok"}


@router.get("/ready", dependencies=[Depends(require_api_key)], summary="Check database readiness")
def readiness(connection: Annotated[Connection, Depends(get_connection)]):
    connection.execute(text("SELECT 1"))
    return {"status": "ready"}
