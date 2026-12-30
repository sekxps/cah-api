from datetime import date

import pytest

PATH = "/api/v1/reports/ipd/dashboard"
FISCAL_YEAR_2567 = {"start_date": "2023-10-01", "end_date": "2024-10-01"}


def datediff(end, start):
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


@pytest.fixture
def ipd_database(database):
    with database.begin() as connection:
        connection.connection.driver_connection.create_function("DATEDIFF", 2, datediff)
        connection.exec_driver_sql(
            "CREATE TABLE ipt (an TEXT PRIMARY KEY, pttype TEXT, "
            "regdate TEXT, dchdate TEXT, adjrw REAL)"
        )
        connection.exec_driver_sql("CREATE TABLE an_stat (an TEXT PRIMARY KEY, los REAL)")
        connection.exec_driver_sql("ALTER TABLE pttype ADD COLUMN hipdata_code TEXT")
        connection.exec_driver_sql("ALTER TABLE pttype ADD COLUMN pcode TEXT")
        connection.exec_driver_sql("ALTER TABLE pttype ADD COLUMN pttype_std_code TEXT")
        connection.exec_driver_sql(
            "INSERT INTO pttype VALUES "
            "('UC', 'Universal coverage', 'UCS', 'UC', '0100'), "
            "('10', 'Self pay', 'SSS', 'A1', '9100'), "
            "('OF', 'Civil servants', 'OFC', 'A2', '1100'), "
            "('SS', 'Social security', 'SSI', 'A7', '4200'), "
            "('LG', 'Local government', 'LGO', 'A2', '1100'), "
            "('41', 'Motor vehicle coverage', 'UCS', 'A9', '6100')"
        )
        connection.exec_driver_sql(
            "INSERT INTO ipt VALUES "
            "('before', 'UC', '2023-09-29', '2023-09-30', 99), "
            "('universal', 'UC', '2023-09-29', '2023-10-01', 0.75), "
            "('self-pay', '10', '2023-10-05', '2023-10-05', 0.375), "
            "('vehicle', '41', '2023-10-04', '2023-10-07', NULL), "
            "('civil', 'OF', '2024-02-21', '2024-02-29', 2.25), "
            "('social', 'SS', '2024-02-29', '2024-02-29', 1.5), "
            "('local', 'LG', '2024-02-27', '2024-02-29', 1), "
            "('unknown', '??', NULL, '2024-02-29', 0.625), "
            "('after', 'UC', '2024-09-30', '2024-10-01', 99), "
            "('open', 'UC', '2024-09-30', NULL, 99)"
        )
        connection.exec_driver_sql(
            "INSERT INTO an_stat VALUES "
            "('universal', 2.125), ('vehicle', 2.5), ('civil', 8.5), ('social', 0)"
        )
    return database


def test_fiscal_year_dashboard_uses_discharge_dates_and_weighted_totals(
    client, headers, ipd_database
):
    response = client.get(PATH, params={**FISCAL_YEAR_2567, "beds": 100}, headers=headers)
    assert response.status_code == 200
    result = response.json()
    assert result["filters"] == {**FISCAL_YEAR_2567, "beds": 100}
    assert result["row_count"] == 12
    assert [row["month"] for row in result["data"]] == [10, 11, 12, *range(1, 10)]
    assert {row["fiscal_year"] for row in result["data"]} == {2567}
    october, november, _, _, february, *_ = result["data"]
    assert october["start_date"] == "2023-10-01"
    assert october["end_date"] == "2023-11-01"
    assert october["stats"]["calendar_days"] == 31
    assert october["stats"]["schemes"]["UCS"]["patient_days"] == 2.125
    assert october["stats"]["schemes"]["PAY"] == {
        "cases": 1,
        "adj_rw": 0.375,
        "patient_days": 1,
        "cmi": 0.375,
        "average_length_of_stay": 1,
    }
    assert october["stats"]["schemes"]["OTH"]["adj_rw"] == 0
    assert november["stats"]["totals"]["cases"] == 0
    assert set(november["stats"]["schemes"]) == {"UCS", "OFC", "SSS", "LGO", "PAY", "OTH"}
    assert february["stats"]["calendar_days"] == 29
    assert february["stats"]["schemes"]["OFC"]["cases"] == 1
    assert february["stats"]["schemes"]["SSS"]["patient_days"] == 0
    assert february["stats"]["schemes"]["LGO"]["patient_days"] == 2
    assert february["stats"]["schemes"]["OTH"]["cases"] == 1
    assert february["stats"]["schemes"]["OTH"]["patient_days"] == 0
    assert result["summary"]["calendar_days"] == 366
    assert result["summary"]["schemes"]["OTH"]["cases"] == 2
    assert result["summary"]["totals"] == pytest.approx(
        {
            "cases": 7,
            "adj_rw": 6.5,
            "patient_days": 16.125,
            "cmi": 6.5 / 7,
            "average_length_of_stay": 16.125 / 7,
        }
    )
    assert result["summary"]["bed_occupancy_rate"] == pytest.approx(16.125 / 366)


def test_partial_months_use_days_in_the_requested_range(client, headers, ipd_database):
    response = client.get(
        PATH, params={"start_date": "2023-10-02", "end_date": "2023-11-03"}, headers=headers
    )
    assert response.status_code == 200
    result = response.json()
    first, last = result["data"]
    assert result["filters"]["beds"] == 120
    assert first["stats"]["calendar_days"] == 30
    assert first["stats"]["totals"]["cases"] == 2
    assert last["stats"]["calendar_days"] == 2
    assert last["stats"]["bed_occupancy_rate"] == 0
    assert result["summary"]["bed_occupancy_rate"] == pytest.approx(3.5 * 100 / (120 * 32))


@pytest.mark.parametrize(
    "changes",
    [
        {"start_date": "2024-10-01"},
        {"start_date": "2023-09-30"},
        {"start_date": "invalid"},
        {"beds": 0},
        {"unknown": "x"},
    ],
)
def test_invalid_dashboard_filters(client, headers, changes):
    response = client.get(PATH, params={**FISCAL_YEAR_2567, **changes}, headers=headers)
    assert response.status_code == 422


def test_over_los(client, headers, ipd_database):
    with ipd_database.begin() as conn:
        for column in ("ward TEXT", "drg TEXT", "rw REAL"):
            conn.exec_driver_sql(f"ALTER TABLE ipt ADD COLUMN {column}")
        conn.exec_driver_sql("UPDATE ipt SET drg='04102', rw=1 WHERE an='vehicle'")
    path = "/api/v1/reports/ipd/over-los"
    params = {**FISCAL_YEAR_2567, "end_date": "2023-11-01", "min_days": 2.125}
    result = client.get(path, params=params, headers=headers)
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    assert result.json()["row_count"] == 1
    assert result.json()["data"][0]["rw"] == 1
    assert result.json()["data"][0]["adjrw"] is None
    assert result.json()["data"][0]["drg"] == "04102"
    assert result.json()["data"][0]["patient_days"] == 2.5
    assert client.get(path, params={**params, "min_days": -1}, headers=headers).status_code == 422
