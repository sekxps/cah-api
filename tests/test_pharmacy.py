from decimal import Decimal

import pytest
from sqlalchemy import text

PATH = "/api/v1/reports/pharmacy/herbal-medicines"
OCTOBER = {"start_date": "2026-10-01", "end_date": "2026-11-01"}


@pytest.fixture
def herbal_data(database):
    license_number = "\u0e27" + "1234"
    with database.begin() as connection:
        for code, position, license_value, active in [
            ("238", 5, license_number, "N"),
            ("0268", 5, license_number, "Y"),
            ("0269", 42, license_number, "Y"),
            ("0270", 43, license_number, "Y"),
            ("N1", 5, None, "N"),
            ("N2", 42, license_number, "Y"),
            ("N3", 43, license_number, "N"),
            ("P1", 1, license_number, "Y"),
            ("P2", 1, license_number, "N"),
            ("P3", 1, "OTHER1234", "Y"),
            ("P4", None, license_number, "Y"),
        ]:
            connection.execute(
                text("INSERT INTO doctor VALUES (:code, :position, :license, :active)"),
                {"code": code, "position": position, "license": license_value, "active": active},
            )
        for code, name in [("1590034", "Herb A"), ("1000466", "Herb B"), ("1590031", "Herb D")]:
            connection.execute(
                text("INSERT INTO drugitems VALUES (:code, :name)"), {"code": code, "name": name}
            )
        for vn, department, an, visit_date in [
            ("HERB1", "019", None, "2026-10-01"),
            ("HERB2", "020", "", "2026-10-31"),
            ("HERB3", "021", "INPATIENT1", "2026-10-02"),
            ("BEFORE", "019", None, "2026-09-30"),
            ("AFTER", "019", None, "2026-11-01"),
        ]:
            connection.execute(
                text("INSERT INTO ovst VALUES (:vn, :department, :an, '01', :visit_date)"),
                {"vn": vn, "department": department, "an": an, "visit_date": visit_date},
            )
        for vn, code, doctor, quantity, unit_price, amount in [
            ("HERB1", "1590034", "238", 2, 10, 20),
            ("HERB1", "1590034", "N1", 3, 20, 60),
            ("HERB1", "1590034", "P1", 4, 30, 120),
            ("HERB1", "1590034", "UNKNOWN", None, None, None),
            ("HERB1", "1590034", "P2", 1, 40, 40),
            ("HERB3", "1590034", "P1", -1, 50, -50),
            ("HERB2", "1000466", "0268", 1.5, 2, 3),
            ("HERB2", "1000466", "0269", 2, 3, 6),
            ("HERB2", "1000466", "0270", 3, 4, 12),
            ("HERB2", "1000466", "N2", 4, 5, 20),
            ("HERB2", "1000466", "N3", 5, 6, 30),
            ("HERB2", "1000466", "P4", 6, 7, 42),
            ("HERB2", "1000466", "P3", 7, 8, 56),
            ("HERB1", "1660005", None, None, None, None),
            ("HERB1", "1590031", "N1", 1, 1.111, 1.11),
            ("HERB1", "1590031", "N1", 1, 1.222, 1.22),
            ("BEFORE", "1590034", "238", 999, 1, 999),
            ("AFTER", "1590034", "238", 999, 1, 999),
            ("NO_VISIT", "1590034", "238", 999, 1, 999),
            ("HERB1", "NOT_HERBAL", "238", 999, 1, 999),
        ]:
            connection.execute(
                text(
                    "INSERT INTO opitemrece (vn, icode, doctor, qty, unitprice, sum_price) "
                    "VALUES (:vn, :code, :doctor, :quantity, :unit_price, :amount)"
                ),
                {
                    "vn": vn,
                    "code": code,
                    "doctor": doctor,
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "amount": amount,
                },
            )


def test_herbal_totals_dates_drug_list_and_all_departments(herbal_data, client, headers):
    response = client.get(PATH, params=OCTOBER, headers=headers)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["filters"] == OCTOBER
    assert body["row_count"] == 4
    assert [row["drug_code"] for row in body["data"]] == [
        "1590034",
        "1000466",
        "1590031",
        "1660005",
    ]
    herb_a = body["data"][0]
    assert herb_a["drug_name"] == "Herb A"
    assert herb_a["dispensing_count"] == 6
    assert herb_a["visit_count"] == 2
    assert Decimal(herb_a["total_quantity"]) == 9
    assert Decimal(herb_a["average_unit_price"]) == 30
    assert Decimal(herb_a["total_amount"]) == 190
    assert sum(row["dispensing_count"] for row in body["data"]) == 16


def test_prescriber_priority_active_licenses_and_unclassified_totals(herbal_data, client, headers):
    data = client.get(PATH, params=OCTOBER, headers=headers).json()["data"]
    herb_a, herb_b = data[:2]
    assert herb_a["thai_medicine_dispensing_count"] == 1
    assert Decimal(herb_a["thai_medicine_quantity"]) == 2
    assert herb_a["nurse_dispensing_count"] == 1
    assert Decimal(herb_a["nurse_quantity"]) == 3
    assert herb_a["physician_dispensing_count"] == 2
    assert Decimal(herb_a["physician_quantity"]) == 3
    assert herb_a["dispensing_count"] > sum(
        herb_a[key]
        for key in (
            "thai_medicine_dispensing_count",
            "nurse_dispensing_count",
            "physician_dispensing_count",
        )
    )
    assert herb_b["dispensing_count"] == 7
    assert herb_b["visit_count"] == 1
    assert Decimal(herb_b["total_quantity"]) == Decimal("28.5")
    assert herb_b["thai_medicine_dispensing_count"] == 3
    assert Decimal(herb_b["thai_medicine_quantity"]) == Decimal("6.5")
    assert herb_b["nurse_dispensing_count"] == 2
    assert Decimal(herb_b["nurse_quantity"]) == 9
    assert herb_b["physician_dispensing_count"] == 1
    assert Decimal(herb_b["physician_quantity"]) == 6


def test_nullable_drug_names_prices_and_decimal_rounding(herbal_data, client, headers):
    data = client.get(PATH, params=OCTOBER, headers=headers).json()["data"]
    by_code = {row["drug_code"]: row for row in data}
    missing = by_code["1660005"]
    assert missing["drug_name"] is None
    assert missing["average_unit_price"] is None
    assert missing["dispensing_count"] == 1
    assert missing["visit_count"] == 1
    for key in (
        "total_quantity",
        "total_amount",
        "physician_quantity",
        "nurse_quantity",
        "thai_medicine_quantity",
    ):
        assert isinstance(missing[key], str)
        assert Decimal(missing[key]) == 0
    assert Decimal(by_code["1590031"]["average_unit_price"]) == Decimal("1.17")
    assert Decimal(by_code["1590031"]["total_amount"]) == Decimal("2.33")


def test_empty_herbal_report(client, headers):
    response = client.get(PATH, params=OCTOBER, headers=headers)
    assert response.status_code == 200
    assert response.json() == {"filters": OCTOBER, "row_count": 0, "data": []}


@pytest.mark.parametrize(
    "changes",
    [
        {"end_date": "2026-10-01"},
        {"end_date": "2026-09-30"},
        {"start_date": "bad-date"},
        {"end_date": "2028-11-01"},
        {"main_dep": "019"},
        {"unexpected": "value"},
    ],
)
def test_herbal_filter_validation(client, headers, changes):
    response = client.get(PATH, params={**OCTOBER, **changes}, headers=headers)
    assert response.status_code == 422


def test_herbal_dates_are_required_and_documented(client, headers):
    assert client.get(PATH, headers=headers).status_code == 422
    schema = client.get("/openapi.json").json()
    endpoint = schema["paths"][PATH]["get"]
    assert {parameter["name"] for parameter in endpoint["parameters"]} == {"start_date", "end_date"}
    assert endpoint["security"] == [{"APIKeyHeader": []}]
    assert endpoint["tags"] == ["Pharmacy"]


def test_original_drug_names_preserve_unicode(herbal_data, client, database, headers):
    native_name = "\u0e02\u0e21\u0e34\u0e49\u0e19\u0e0a\u0e31\u0e19"
    with database.begin() as connection:
        connection.execute(
            text("UPDATE drugitems SET name = :name WHERE icode = '1590034'"),
            {"name": native_name},
        )
    data = client.get(PATH, params=OCTOBER, headers=headers).json()["data"]
    assert data[0]["drug_name"] == native_name
