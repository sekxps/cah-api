from decimal import Decimal

import pytest
from sqlalchemy import text

PATH = "/api/v1/reports/thai-medicine/details"


@pytest.fixture
def split_organs(database):
    with database.begin() as connection:
        connection.execute(
            text(
                "DELETE FROM health_med_service_operation "
                "WHERE health_med_service_id = 1 AND health_med_operation_item_id = 8"
            )
        )
        for organ_id, price in [(1, 50), (2, 150)]:
            connection.execute(
                text(
                    "INSERT INTO health_med_service_operation "
                    "(health_med_service_id, health_med_provider_id, health_med_operation_item_id, "
                    "service_icode, service_price, health_med_organ_id) "
                    "VALUES (1, 1, 8, 'ignored', :price, :organ_id)"
                ),
                {"price": price, "organ_id": organ_id},
            )


def test_organ_split_preserves_shared_billing_and_summary_totals(
    split_organs, client, headers, filters
):
    response = client.get(PATH, params=filters, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["row_count"] == 8
    rows = body["data"]
    operation8 = {row["organ_id"]: row for row in rows if row["operation_id"] == 8}
    assert set(operation8) == {1, 2}
    assert operation8[1]["organ_name"] == "Back"
    assert operation8[2]["organ_name"] == "Leg"
    assert Decimal(operation8[1]["allocated_revenue"]) == 60
    assert Decimal(operation8[2]["allocated_revenue"]) == 180
    for row in operation8.values():
        assert row["procedure_count"] == row["visit_count"] == row["patient_count"] == 1
        assert row["allocation_status"] == "allocated"
        assert row["issue_count"] == 0
    package = [row for row in rows if row["billing_icode"] == "3002651"]
    assert sum(Decimal(row["allocated_revenue"]) for row in package) == 600
    assert sum(Decimal(row["allocated_revenue"]) for row in rows) == 940
    summary = client.get(PATH.replace("/details", "/summary"), params=filters, headers=headers)
    assert summary.status_code == 200
    totals = summary.json()["data"]
    assert sum(row["procedure_count"] for row in rows) == totals["total_procedures"] == 9
    assert sum(Decimal(row["base_value"]) for row in rows) == Decimal(totals["base_value"]) == 850
    assert sum(row["issue_count"] for row in rows) == 4


def test_zero_weight_organ_uses_package_weight_not_organ_weight(
    split_organs, client, database, headers, filters
):
    with database.begin() as connection:
        connection.execute(
            text(
                "UPDATE health_med_service_operation SET service_price = "
                "CASE WHEN health_med_organ_id = 1 THEN 0 ELSE 200 END "
                "WHERE health_med_service_id = 1 AND health_med_operation_item_id = 8"
            )
        )
    rows = client.get(PATH, params=filters, headers=headers).json()["data"]
    organ = next(row for row in rows if row["operation_id"] == 8 and row["organ_id"] == 1)
    assert Decimal(organ["allocated_revenue"]) == 0
    assert organ["allocation_status"] == "allocated"
    assert organ["issue_count"] == 0
    package = [row for row in rows if row["billing_icode"] == "3002651"]
    assert sum(Decimal(row["allocated_revenue"]) for row in package) == 600


@pytest.mark.parametrize(
    "organ_id, expected_name",
    [
        (0, "Unspecified organ code"),
        (None, "Organ not found"),
        (999, "Organ not found"),
        (3, "Organ not found"),
        (1, "Back"),
    ],
)
def test_organ_names_and_missing_lookup_records(
    client, database, headers, filters, organ_id, expected_name
):
    with database.begin() as connection:
        connection.execute(
            text(
                "UPDATE health_med_service_operation SET health_med_organ_id = :organ_id "
                "WHERE health_med_service_id = 1 AND health_med_operation_item_id = 8"
            ),
            {"organ_id": organ_id},
        )
    response = client.get(PATH, params=filters, headers=headers)
    assert response.status_code == 200
    organ = next(row for row in response.json()["data"] if row["operation_id"] == 8)
    assert organ["organ_id"] == organ_id
    assert organ["organ_name"] == expected_name
    assert organ["procedure_count"] == 2
    assert Decimal(organ["allocated_revenue"]) == 240


def test_zero_and_null_organ_ids_remain_separate_groups(
    split_organs, client, database, headers, filters
):
    with database.begin() as connection:
        connection.execute(
            text(
                "UPDATE health_med_service_operation SET health_med_organ_id = "
                "CASE WHEN health_med_organ_id = 1 THEN 0 ELSE NULL END "
                "WHERE health_med_service_id = 1 AND health_med_operation_item_id = 8"
            )
        )
    rows = client.get(PATH, params=filters, headers=headers).json()["data"]
    organs = {row["organ_id"]: row for row in rows if row["operation_id"] == 8}
    assert set(organs) == {0, None}
    assert organs[0]["organ_name"] == "Unspecified organ code"
    assert organs[None]["organ_name"] == "Organ not found"
    assert Decimal(organs[0]["allocated_revenue"]) == 60
    assert Decimal(organs[None]["allocated_revenue"]) == 180


def test_original_organ_names_preserve_unicode(split_organs, client, database, headers, filters):
    native_name = "\u0e2b\u0e25\u0e31\u0e07"
    with database.begin() as connection:
        connection.execute(
            text(
                "UPDATE health_med_organ SET health_med_organ_name = :name "
                "WHERE health_med_organ_id = 1"
            ),
            {"name": native_name},
        )
    rows = client.get(PATH, params=filters, headers=headers).json()["data"]
    organ = next(row for row in rows if row["organ_id"] == 1)
    assert organ["organ_name"] == native_name
