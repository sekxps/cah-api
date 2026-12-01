from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.core.database import get_connection

PREFIX = "/api/v1/reports/thai-medicine"


def test_source_provider_names_preserve_unicode(client, database, headers, filters):
    native_name = "\u0e19\u0e32\u0e22 \u0e01"
    with database.begin() as connection:
        connection.execute(
            text(
                "UPDATE health_med_provider SET health_med_provider_fname = :name "
                "WHERE health_med_provider_id = 1"
            ),
            {"name": native_name},
        )
    response = client.get(f"{PREFIX}/details", params=filters, headers=headers)
    assert response.status_code == 200
    providers = [row for row in response.json()["data"] if row["provider_id"] == 1]
    assert providers
    assert all(row["provider_name"] == native_name for row in providers)


def test_summary_counts_and_department_date_inpatient_filters(client, headers, filters):
    response = client.get(f"{PREFIX}/summary", params=filters, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["filters"] == filters
    assert body["data"] == {
        "total_procedures": 9,
        "total_visits": 7,
        "total_patients": 6,
        "base_value": "850.0",
    }
    assert response.headers["cache-control"] == "no-store"


def test_shared_billing_allocated_once_and_repeated_operations_counted(client, headers, filters):
    response = client.get(f"{PREFIX}/details", params=filters, headers=headers)
    assert response.status_code == 200
    body = response.json()
    rows = body["data"]
    assert body["row_count"] == 7
    shared = [row for row in rows if row["billing_icode"] == "3002651"]
    assert sum(Decimal(row["allocated_revenue"]) for row in shared) == Decimal("600")
    by_operation = {row["operation_id"]: row for row in shared}
    assert Decimal(by_operation[8]["allocated_revenue"]) == Decimal("240")
    assert by_operation[8]["procedure_count"] == 2
    assert by_operation[8]["visit_count"] == 1
    assert Decimal(by_operation[9]["allocated_revenue"]) == Decimal("360")
    assert by_operation[8]["pttype_name"] == "Test coverage"
    assert by_operation[8]["allocation_status"] == "allocated"
    assert sum(row["procedure_count"] for row in rows) == 9
    assert sum(Decimal(row["base_value"]) for row in rows) == Decimal("850")
    assert sum(Decimal(row["allocated_revenue"]) for row in rows) == Decimal("940")
    revenues = [Decimal(row["allocated_revenue"]) for row in rows]
    assert revenues == sorted(revenues, reverse=True)


def test_issue_counts_nulls_fallback_codes_and_billing_date_filter(client, headers, filters):
    rows = client.get(f"{PREFIX}/details", params=filters, headers=headers).json()["data"]
    assert sum(row["issue_count"] for row in rows) == 4
    unknown = next(row for row in rows if row["operation_id"] == 0)
    assert unknown["provider_id"] == 0
    assert unknown["provider_name"] == "Unspecified provider"
    assert unknown["operation_name"] == "Unspecified procedure"
    assert unknown["billing_icode"] == ""
    assert unknown["allocation_status"] == "requires_review"
    for operation in (10, 11):
        row = next(row for row in rows if row["operation_id"] == operation)
        assert row["issue_count"] == 1
        assert Decimal(row["allocated_revenue"]) == 0
    custom = next(row for row in rows if row["operation_id"] == 12)
    assert custom["billing_icode"] == "CUSTOM"
    assert Decimal(custom["allocated_revenue"]) == 90
    # Same operation/provider/insurance groups aggregate even across different visits.
    operation7 = next(row for row in rows if row["operation_id"] == 7)
    assert operation7["visit_count"] == 2
    assert operation7["issue_count"] == 1
    assert operation7["allocation_status"] == "requires_review"
    assert Decimal(operation7["allocated_revenue"]) == 250


@pytest.mark.parametrize("endpoint", ["summary", "details"])
def test_empty_reports(client, headers, filters, endpoint):
    response = client.get(
        f"{PREFIX}/{endpoint}", params={**filters, "main_dep": "999"}, headers=headers
    )
    assert response.status_code == 200
    data = response.json()["data"]
    if endpoint == "summary":
        assert data == {
            "total_procedures": 0,
            "total_visits": 0,
            "total_patients": 0,
            "base_value": "0",
        }
    else:
        assert data == []
        assert response.json()["row_count"] == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"end_date": "2026-01-01"},
        {"end_date": "2025-12-31"},
        {"start_date": "bad-date"},
        {"end_date": "2028-01-01"},
        {"main_dep": "  "},
        {"unexpected": "value"},
    ],
)
def test_invalid_filters(client, headers, filters, changes):
    response = client.get(f"{PREFIX}/summary", params={**filters, **changes}, headers=headers)
    assert response.status_code == 422


@pytest.mark.parametrize("path", [f"{PREFIX}/summary", f"{PREFIX}/details", "/health/ready"])
@pytest.mark.parametrize("key", [None, "wrong-key"])
def test_authentication_before_database(client, filters, path, key):
    def must_not_connect():
        raise AssertionError("Unauthorized requests must not connect to the database")

    client.app.dependency_overrides[get_connection] = must_not_connect
    response = client.get(path, params=filters, headers={"X-API-Key": key} if key else {})
    assert response.status_code == 401


def test_parameter_binding_blocks_sql_injection(client, headers, filters):
    response = client.get(
        f"{PREFIX}/summary", params={**filters, "main_dep": "' OR 1=1 --"}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["data"]["total_procedures"] == 0


def test_health_and_readiness(client, headers):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/health/ready", headers=headers).json() == {"status": "ready"}


def test_database_failure_does_not_expose_sql_or_secrets(client, headers, filters, caplog):
    def fail_connection():
        raise OperationalError("SELECT secret FROM patients", {"password": "secret"}, Exception())

    client.app.dependency_overrides[get_connection] = fail_connection
    response = client.get(f"{PREFIX}/summary", params=filters, headers=headers)
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert "secret" not in response.text + caplog.text


def test_openapi_security_and_response_models(client):
    schema = client.get("/openapi.json").json()
    operation = schema["paths"][f"{PREFIX}/details"]["get"]
    assert operation["security"] == [{"APIKeyHeader": []}]
    assert schema["components"]["securitySchemes"]["APIKeyHeader"]["name"] == "X-API-Key"
    assert {param["name"] for param in operation["parameters"]} == {
        "start_date",
        "end_date",
        "main_dep",
    }
