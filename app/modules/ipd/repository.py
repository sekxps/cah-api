from calendar import monthrange
from collections.abc import Sequence
from datetime import timedelta
from decimal import Decimal
from importlib.resources import files

from sqlalchemy import Connection, text

from app.modules.ipd.schemas import (
    DashboardFilters,
    DashboardResponse,
    DischargeMetrics,
    MonthRow,
    OverLosFilters,
    OverLosResponse,
    PeriodMetrics,
    Scheme,
    Stay,
)

DASHBOARD_SQL = text(
    files("app.modules.ipd").joinpath("sql/dashboard.sql").read_text(encoding="utf-8")
)


def sum_metrics(groups: Sequence[DischargeMetrics]) -> DischargeMetrics:
    return DischargeMetrics(
        cases=sum(group.cases for group in groups),
        adj_rw=sum((group.adj_rw for group in groups), Decimal(0)),
        patient_days=sum((group.patient_days for group in groups), Decimal(0)),
    )


def summarize_period(
    monthly_groups: Sequence[dict[Scheme, DischargeMetrics]], calendar_days: int, beds: int
) -> PeriodMetrics:
    schemes = {
        scheme: sum_metrics([group[scheme] for group in monthly_groups if scheme in group])
        for scheme in Scheme
    }
    totals = sum_metrics(list(schemes.values()))
    return PeriodMetrics(
        calendar_days=calendar_days,
        totals=totals,
        schemes=schemes,
        bed_occupancy_rate=totals.patient_days * 100 / (beds * calendar_days),
    )


def get_dashboard(connection: Connection, filters: DashboardFilters) -> DashboardResponse:
    rows = connection.execute(
        DASHBOARD_SQL, {"start_date": filters.start_date, "end_date": filters.end_date}
    ).mappings()
    groups_by_month: dict[str, dict[Scheme, DischargeMetrics]] = {}
    for row in rows:
        groups_by_month.setdefault(row["discharge_month"], {})[Scheme(row["scheme"])] = (
            DischargeMetrics.model_validate(row)
        )

    data: list[MonthRow] = []
    start_date = filters.start_date
    while start_date < filters.end_date:
        days_left_in_month = monthrange(start_date.year, start_date.month)[1] - start_date.day + 1
        days = min(days_left_in_month, (filters.end_date - start_date).days)
        end_date = start_date + timedelta(days=days)
        groups = groups_by_month.get(start_date.isoformat()[:7], {})
        data.append(
            MonthRow(
                start_date=start_date,
                end_date=end_date,
                stats=summarize_period([groups], days, filters.beds),
            )
        )
        start_date = end_date

    summary = summarize_period(
        list(groups_by_month.values()), (filters.end_date - filters.start_date).days, filters.beds
    )
    return DashboardResponse(filters=filters, row_count=len(data), summary=summary, data=data)


OVER_LOS_SQL = text(
    files("app.modules.ipd").joinpath("sql/over_los.sql").read_text(encoding="utf-8")
)


def get_over_los(connection: Connection, filters: OverLosFilters) -> OverLosResponse:
    params = filters.model_dump()
    params["min_days"] = float(filters.min_days)
    rows = connection.execute(OVER_LOS_SQL, params).mappings()
    stays = [Stay.model_validate(row) for row in rows]
    return OverLosResponse(filters=filters, row_count=len(stays), data=stays)
