from decimal import Decimal

import pytest
from sqlalchemy import event

PREFIX = "/api/v2/reports/thai-medicine"
JANUARY_TO_FEBRUARY_1 = {"start_date": "2026-01-01", "end_date": "2026-02-01"}


@pytest.fixture
def v2_data(database):
    @event.listens_for(database, "before_cursor_execute", retval=True)
    def sqlite_report_syntax(connection, cursor, statement, parameters, context, executemany):
        # Translate the MySQL date and decimal expressions for the synthetic database.
        statement = statement.replace(
            "DATE_ADD(CAST(? AS DATE), INTERVAL 1 DAY)", "DATE(?, '+1 day')"
        )
        statement = statement.replace("CAST(? AS DATE)", "DATE(?)")
        statement = statement.replace("CAST(b.amount AS DECIMAL(24,8))", "CAST(b.amount AS REAL)")
        return statement, parameters

    with database.begin() as connection:
        statements = (
            "ALTER TABLE health_med_provider ADD COLUMN health_med_provider_full_name TEXT",
            "UPDATE health_med_provider "
            "SET health_med_provider_full_name = health_med_provider_fname",
            "ALTER TABLE health_med_service_operation ADD COLUMN "
            "health_med_service_operation_id INTEGER",
            "ALTER TABLE health_med_service_operation ADD COLUMN health_med_operation_type_id "
            "INTEGER",
            "ALTER TABLE health_med_service_operation ADD COLUMN "
            "health_med_service_operation_time_minute INTEGER DEFAULT 10",
            "UPDATE health_med_service_operation SET health_med_operation_type_id = 78 "
            "WHERE health_med_operation_item_id = 12",
            "INSERT INTO health_med_service VALUES "
            "(12, '2026-01-10', 'HN12', 'VN12'), "
            "(13, '2026-02-01 23:59:59', NULL, NULL), "
            "(14, '2026-01-10', 'HN14', 'VN14'), "
            "(15, '2025-12-31', 'HN1', 'VN1')",
            "INSERT INTO health_med_service_operation "
            "(health_med_service_id, health_med_provider_id, health_med_operation_item_id, "
            "service_icode, service_price) VALUES "
            "(12, 1, 11, NULL, 15), (13, NULL, 11, 'UNLINKED', 20), "
            "(15, 1, 12, ' 3002651 ', 100)",
            "UPDATE health_med_service_operation SET health_med_service_operation_id = rowid",
            "INSERT INTO ovst VALUES ('VN14', '001', NULL, '80', '2026-01-10')",
            "UPDATE ovst SET pttype = '80' WHERE vn IN ('VN1', 'VN2', 'VN7', 'VN8', 'VN11')",
            "UPDATE ovst SET pttype = '30' WHERE vn IN ('VN3', 'VN9')",
            "INSERT INTO opitemrece (vn, icode, qty, sum_price) VALUES "
            "('VN1', '3002645', 1.5, 10), ('VN1', '3002645', 1, 20), "
            "('VN2', '3002645', 1, 10), ('VN2', '3002645', 1, -10), "
            "('VN3', '3002645', 1, -5), ('VN9', '3002645', 1, 10)",
        )
        for statement in statements:
            connection.exec_driver_sql(statement)


def test_v2_summary_reconciles_exclusions_and_includes_end_date(v2_data, client, headers):
    response = client.get(f"{PREFIX}/summary", params=JANUARY_TO_FEBRUARY_1, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["filters"] == {**JANUARY_TO_FEBRUARY_1, "main_dep": None}
    totals = body["data"]
    assert totals["total_services"] == 10
    assert totals["total_visits"] == 9
    assert totals["total_patients"] == 8
    assert totals["all_services"] == 13
    assert totals["services_without_operation"] == 1
    assert totals["unmatched_services"] == 2
    assert totals["total_procedures"] == 12
    assert totals["all_procedures"] == 14
    assert totals["total_minutes"] == 120
    assert totals["all_minutes"] == 140
    assert Decimal(totals["base_value"]) == 30810
    assert Decimal(totals["all_base_value"]) == 30885

    response = client.get(f"{PREFIX}/excluded-items", params=JANUARY_TO_FEBRUARY_1, headers=headers)
    assert response.status_code == 200
    rows = {row["operation_id"]: row for row in response.json()["data"]}
    assert set(rows) == {None, 12}
    assert rows[None]["type_id"] is None
    assert rows[None]["operation_name"] is None
    assert rows[12]["type_id"] == 78
    assert rows[12]["operation_name"] == "Procedure 12"
    excluded_count = sum(row["operation_count"] for row in rows.values())
    assert excluded_count == totals["excluded_procedures"] == 2
    assert sum(Decimal(row["base_value"]) for row in rows.values()) == 75


def test_v2_details_keeps_weights_from_outside_the_report(v2_data, client, headers):
    response = client.get(f"{PREFIX}/details", params=JANUARY_TO_FEBRUARY_1, headers=headers)
    assert response.status_code == 200
    body = response.json()
    rows = body["data"]
    assert body["row_count"] == len(rows)
    package = {row["operation_id"]: row for row in rows if row["billing_icode"] == "3002651"}
    assert set(package) == {8, 9}
    assert package[8]["operation_count"] == 2
    assert package[8]["total_minutes"] == 20
    assert package[8]["provider_name"] == "Provider A"
    assert Decimal(package[8]["allocated_revenue"]) == 200
    assert Decimal(package[9]["allocated_revenue"]) == 300
    assert sum(row["operation_count"] for row in rows) == 12
    assert sum(row["issue_count"] for row in rows) == 7
    unmatched = next(row for row in rows if row["billing_icode"] == "UNLINKED")
    assert unmatched["provider_id"] is None
    assert unmatched["visit_count"] == 0
    assert sum(Decimal(row["allocated_revenue"]) for row in rows) == 860


def test_v2_copay_scopes_net_bill_lines_and_count_distinct_patients(v2_data, client, headers):
    response = client.get(f"{PREFIX}/copay", params=JANUARY_TO_FEBRUARY_1, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["filters"]["scope"] == "thai_items"
    assert body["row_count"] == 4
    assert body["summary"]["visit_count"] == 6
    assert body["summary"]["patient_count"] == 5
    assert Decimal(body["summary"]["fee_amount"]) == 35
    assert Decimal(body["summary"]["avg_fee_per_visit"]) == Decimal("5.83")
    uc_positive, uc_other, sss_positive, sss_other = body["data"]
    assert (uc_positive["right_group"], uc_positive["payment_group"]) == ("UC", "positive")
    assert Decimal(uc_positive["fee_qty"]) == Decimal("2.5")
    assert uc_other["visit_count"] == 3
    assert uc_other["zero_fee_visits"] == 1
    assert uc_other["no_fee_visits"] == 2
    assert sss_positive["visit_count"] == 1
    assert sss_other["negative_fee_visits"] == 1

    response = client.get(
        f"{PREFIX}/copay",
        params={**JANUARY_TO_FEBRUARY_1, "scope": "all_services"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["summary"]["visit_count"] == 8
    assert response.json()["summary"]["no_fee_visits"] == 4


def test_v2_copay_counts_conflicting_patient_ids_once(v2_data, client, database, headers):
    with database.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO health_med_service VALUES (16, '2026-01-10', 'HN-other', 'VN1')"
        )
    response = client.get(
        f"{PREFIX}/copay",
        params={**JANUARY_TO_FEBRUARY_1, "scope": "all_services"},
        headers=headers,
    )
    assert response.status_code == 200
    row = response.json()["data"][0]
    assert row["visit_count"] == 1
    assert row["unresolved_hn_visits"] == 1
    assert row["patient_count"] == 0
    assert Decimal(row["fee_amount"]) == 30


def test_v2_accepts_one_day_and_preserves_department_codes(v2_data, client, headers):
    filters = {"start_date": "2026-02-01", "end_date": "2026-02-01"}
    response = client.get(
        f"{PREFIX}/summary", params={**filters, "main_dep": " 001 "}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["filters"]["main_dep"] == "001"
    assert response.json()["data"]["total_services"] == 1
    response = client.get(f"{PREFIX}/summary", params={**filters, "main_dep": " "}, headers=headers)
    assert response.status_code == 200
    assert response.json()["filters"]["main_dep"] is None
    assert response.json()["data"]["total_services"] == 2


@pytest.mark.parametrize(
    ("endpoint", "changes"),
    [
        ("summary", {"end_date": "2025-12-31"}),
        ("details", {"end_date": "2027-01-02"}),
        ("copay", {"scope": "invalid"}),
        ("excluded-items", {"scope": "all_services"}),
    ],
)
def test_v2_rejects_invalid_filters(client, headers, endpoint, changes):
    response = client.get(
        f"{PREFIX}/{endpoint}", params={**JANUARY_TO_FEBRUARY_1, **changes}, headers=headers
    )
    assert response.status_code == 422


@pytest.mark.parametrize("endpoint", ["summary", "details", "copay", "excluded-items"])
def test_v2_empty_department(v2_data, client, headers, endpoint):
    response = client.get(
        f"{PREFIX}/{endpoint}",
        params={**JANUARY_TO_FEBRUARY_1, "main_dep": "999"},
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    if endpoint == "summary":
        assert body["data"]["all_services"] == 0
    elif endpoint == "copay":
        assert body["row_count"] == 4
        assert body["summary"]["visit_count"] == 0
        assert body["summary"]["avg_fee_per_visit"] is None
        assert all(row["visit_count"] == 0 for row in body["data"])
    else:
        assert body["row_count"] == 0
        assert body["data"] == []
