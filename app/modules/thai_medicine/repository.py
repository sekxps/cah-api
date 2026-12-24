from importlib.resources import files

from sqlalchemy import Connection, bindparam, text
from sqlalchemy.sql.elements import TextClause

from app.common.schemas import ReportFilters
from app.modules.thai_medicine.schemas import (
    CopayFilters,
    CopayResponse,
    CopayRow,
    CopayTotals,
    DetailRow,
    DetailsV2Response,
    DetailV2Row,
    ExcludedItemRow,
    ExcludedItemsResponse,
    SummaryData,
    SummaryV2Data,
    SummaryV2Response,
    ThaiMedicineFilters,
)

SQL_DIR = files("app.modules.thai_medicine").joinpath("sql")
THAI_OPERATION_IDS = (7, 8, 9, 10, 11, 16, 26, 37, 65, 74, 87, 92, 95)


def _load_sql(filename: str) -> TextClause:
    return text(SQL_DIR.joinpath(filename).read_text(encoding="utf-8"))


SUMMARY_SQL = _load_sql("summary.sql")
DETAILS_SQL = _load_sql("details.sql")


def _load_v2_sql(filename: str) -> TextClause:
    return _load_sql(filename).bindparams(
        bindparam("thai_operation_ids", THAI_OPERATION_IDS, expanding=True)
    )


SUMMARY_V2_SQL = _load_v2_sql("v2_summary.sql")
DETAILS_V2_SQL = _load_v2_sql("v2_details.sql")
COPAY_SQL = _load_v2_sql("v2_copay.sql")
EXCLUDED_ITEMS_SQL = _load_v2_sql("v2_excluded_items.sql")


def get_summary(connection: Connection, filters: ReportFilters) -> SummaryData:
    row = connection.execute(SUMMARY_SQL, filters.model_dump()).mappings().one()
    return SummaryData.model_validate(row)


def get_details(connection: Connection, filters: ReportFilters) -> list[DetailRow]:
    rows = connection.execute(DETAILS_SQL, filters.model_dump()).mappings().all()
    return [DetailRow.model_validate(row) for row in rows]


def get_summary_v2(connection: Connection, filters: ThaiMedicineFilters) -> SummaryV2Response:
    row = connection.execute(SUMMARY_V2_SQL, filters.model_dump()).mappings().one()
    return SummaryV2Response(filters=filters, data=SummaryV2Data.model_validate(row))


def get_details_v2(connection: Connection, filters: ThaiMedicineFilters) -> DetailsV2Response:
    rows = connection.execute(DETAILS_V2_SQL, filters.model_dump()).mappings().all()
    return DetailsV2Response(
        filters=filters, row_count=len(rows), data=[DetailV2Row.model_validate(row) for row in rows]
    )


def get_copay(connection: Connection, filters: CopayFilters) -> CopayResponse:
    rows = connection.execute(COPAY_SQL, filters.model_dump()).mappings().all()
    # The SQL orders the four coverage/payment buckets before the combined total.
    *buckets, totals = rows
    return CopayResponse(
        filters=filters,
        row_count=len(buckets),
        summary=CopayTotals.model_validate(totals),
        data=[CopayRow.model_validate(row) for row in buckets],
    )


def get_excluded_items(
    connection: Connection, filters: ThaiMedicineFilters
) -> ExcludedItemsResponse:
    rows = connection.execute(EXCLUDED_ITEMS_SQL, filters.model_dump()).mappings().all()
    return ExcludedItemsResponse(
        filters=filters,
        row_count=len(rows),
        data=[ExcludedItemRow.model_validate(row) for row in rows],
    )
