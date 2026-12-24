import pytest

from app.core.database import get_connection


def test_root_describes_hospital_api_without_database(client):
    def must_not_connect():
        raise AssertionError("Discovery must not require a database connection")

    client.app.dependency_overrides[get_connection] = must_not_connect
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {
        "name": "CAH Hospital API",
        "version": "0.5.0",
        "docs_url": "/docs",
        "api_url": "/api/v1",
        "modules_url": "/api/v1/modules",
    }


def test_catalog_matches_registered_openapi_routes(client, headers):
    response = client.get("/api/v1/modules", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["row_count"] == 4
    modules = {module["id"]: module for module in body["data"]}
    assert set(modules) == {"reference", "thai-medicine", "pharmacy", "ipd"}
    assert {
        endpoint["path"]
        for endpoint in modules["thai-medicine"]["endpoints"]
        if endpoint["path"].startswith("/api/v2/")
    } == {
        f"/api/v2/reports/thai-medicine/{report}"
        for report in ("summary", "details", "copay", "excluded-items")
    }
    schema = client.get("/openapi.json").json()
    for module in modules.values():
        assert module["endpoints"]
        for endpoint in module["endpoints"]:
            operation = schema["paths"][endpoint["path"]][endpoint["method"].lower()]
            assert operation["summary"] == endpoint["summary"]
            assert operation["security"] == [{"APIKeyHeader": []}]
    assert client.get("/api/v1", headers=headers).json() == client.get("/").json()


def test_departments_are_shared_reference_data_preserving_codes(client, headers):
    response = client.get("/api/v1/reference/departments", headers=headers)
    assert response.status_code == 200
    assert response.json() == {
        "row_count": 2,
        "data": [
            {"code": "001", "name": "Thai Traditional Medicine"},
            {"code": "002", "name": "Outpatient"},
        ],
    }


@pytest.mark.parametrize("key", [None, "wrong-key"])
def test_all_versioned_endpoints_require_authentication(client, filters, key):
    def must_not_connect():
        raise AssertionError("Unauthorized requests must not connect to the database")

    client.app.dependency_overrides[get_connection] = must_not_connect
    schema = client.get("/openapi.json").json()
    headers = {"X-API-Key": key} if key else {}
    paths = [path for path in schema["paths"] if path.startswith(("/api/v1", "/api/v2"))]
    assert "/api/v1/reference/departments" in paths
    for path in paths:
        response = client.get(
            path, params=filters if "/reports/" in path else None, headers=headers
        )
        assert response.status_code == 401


def test_departments_empty_database(client, database, headers):
    with database.begin() as connection:
        connection.exec_driver_sql("DELETE FROM kskdepartment")
    assert client.get("/api/v1/reference/departments", headers=headers).json() == {
        "row_count": 0,
        "data": [],
    }
