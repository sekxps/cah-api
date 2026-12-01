from importlib.resources import files

from sqlalchemy import Connection, text

from app.common.schemas import ReportFilters
from app.modules.thai_medicine.schemas import DetailRow, SummaryData

SUMMARY_SQL = text(
    files("app.modules.thai_medicine").joinpath("sql/summary.sql").read_text(encoding="utf-8")
)
DETAILS_SQL = text(
    files("app.modules.thai_medicine").joinpath("sql/details.sql").read_text(encoding="utf-8")
)


def get_summary(connection: Connection, filters: ReportFilters) -> SummaryData:
    row = connection.execute(SUMMARY_SQL, filters.model_dump()).mappings().one()
    return SummaryData.model_validate(row)


def get_details(connection: Connection, filters: ReportFilters) -> list[DetailRow]:
    rows = connection.execute(DETAILS_SQL, filters.model_dump()).mappings().all()
    return [DetailRow.model_validate(row) for row in rows]
