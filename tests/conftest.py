import sqlite3
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.database import get_connection
from app.main import create_app

API_KEY = "test-only-api-key-with-more-than-32-characters"


@pytest.fixture
def settings():
    return Settings(
        _env_file=None,
        api_key=API_KEY,
        db_host="127.0.0.1",
        db_name="test",
        db_user="test",
        db_password="test",
    )


@pytest.fixture
def database():
    # Execute the actual report SQL on synthetic data. SQLite is a local logic
    # check; MySQL/MariaDB compatibility still needs verification on that server.
    sqlite3.register_adapter(date, lambda value: value.isoformat())
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    definitions = [
        "CREATE TABLE kskdepartment (depcode TEXT, department TEXT)",
        "CREATE TABLE health_med_service "
        "(health_med_service_id INTEGER, service_date TEXT, hn TEXT, vn TEXT)",
        "CREATE TABLE health_med_service_operation "
        "(health_med_service_id INTEGER, health_med_provider_id INTEGER, "
        "health_med_operation_item_id INTEGER, service_icode TEXT, service_price REAL, "
        "health_med_organ_id INTEGER)",
        "CREATE TABLE health_med_operation_item "
        "(health_med_operation_item_id INTEGER, health_med_operation_item_name TEXT)",
        "CREATE TABLE health_med_provider "
        "(health_med_provider_id INTEGER, health_med_provider_fname TEXT)",
        "CREATE TABLE health_med_organ (health_med_organ_id INTEGER, health_med_organ_name TEXT)",
        "CREATE TABLE ovst (vn TEXT, main_dep TEXT, an TEXT, pttype TEXT, vstdate TEXT)",
        "CREATE TABLE pttype (pttype TEXT, name TEXT)",
        "CREATE TABLE opitemrece "
        "(vn TEXT, icode TEXT, sum_price REAL, doctor TEXT, qty REAL, unitprice REAL)",
        "CREATE TABLE doctor (code TEXT, position_id INTEGER, licenseno TEXT, active TEXT)",
        "CREATE TABLE drugitems (icode TEXT, name TEXT)",
    ]
    with engine.begin() as connection:
        for definition in definitions:
            connection.exec_driver_sql(definition)
        connection.exec_driver_sql(
            "INSERT INTO kskdepartment VALUES "
            "('002', 'Outpatient'), ('001', 'Thai Traditional Medicine')"
        )
        connection.exec_driver_sql("INSERT INTO pttype VALUES ('01', 'Test coverage')")
        connection.exec_driver_sql(
            "INSERT INTO health_med_provider VALUES (1, 'Provider A'), (2, 'Provider B')"
        )
        connection.exec_driver_sql(
            "INSERT INTO health_med_organ VALUES "
            "(0, 'Ignored zero label'), (1, 'Back'), (2, 'Leg'), (3, NULL)"
        )
        for operation in (7, 8, 9, 10, 11, 12):
            connection.execute(
                text("INSERT INTO health_med_operation_item VALUES (:id, :name)"),
                {"id": operation, "name": f"Procedure {operation}"},
            )

        visits = [
            (1, "2026-01-01", "HN1", "001", None, "2026-01-01"),
            (2, "2026-01-10", "HN1", "001", "", "2026-01-10"),
            (3, "2026-01-10", "HN3", "001", "AN1", "2026-01-10"),
            (4, "2026-01-10", "HN4", "002", None, "2026-01-10"),
            (5, "2026-02-01", "HN5", "001", None, "2026-02-01"),
            (6, "2025-12-31", "HN6", "001", None, "2025-12-31"),
            (7, "2026-01-12", "HN7", "001", None, "2026-01-12"),
            (8, "2026-01-12", "HN8", "001", None, "2026-01-12"),
            (9, "2026-01-12", "HN9", "001", None, "2026-01-12"),
            (10, "2026-01-12", "HN10", "001", None, "2026-01-12"),
            (11, "2026-01-12", "HN11", "001", None, "2025-12-31"),
        ]
        for visit_id, service_date, hn, dep, an, vstdate in visits:
            connection.execute(
                text("INSERT INTO health_med_service VALUES (:id, :date, :hn, :vn)"),
                {"id": visit_id, "date": service_date, "hn": hn, "vn": f"VN{visit_id}"},
            )
            connection.execute(
                text("INSERT INTO ovst VALUES (:vn, :dep, :an, '01', :date)"),
                {"vn": f"VN{visit_id}", "dep": dep, "an": an, "date": vstdate},
            )

        operations = [
            (1, 1, 8, "ignored", 100),
            (1, 1, 8, "ignored", 100),
            (1, 2, 9, "ignored", 300),
            (2, 1, 7, "ignored", 200),
            *[(visit_id, 1, 7, "ignored", 10000) for visit_id in (3, 4, 5, 6)],
            (7, None, None, "   ", None),
            (8, 1, 11, "MISSING", 50),
            (9, 1, 10, "ignored", 0),
            (10, 1, 12, " CUSTOM ", 75),
            (11, 1, 7, "ignored", 25),
        ]
        for service_id, provider, operation, icode, price in operations:
            connection.execute(
                text(
                    "INSERT INTO health_med_service_operation "
                    "(health_med_service_id, health_med_provider_id, "
                    "health_med_operation_item_id, service_icode, service_price) "
                    "VALUES (:id, :provider, :operation, :icode, :price)"
                ),
                dict(
                    id=service_id, provider=provider, operation=operation, icode=icode, price=price
                ),
            )
        for vn, icode, price in [
            ("VN1", "3002651", 200),
            ("VN1", "3002651", 400),
            ("VN2", "3002653", 250),
            ("VN9", "3002654", 80),
            ("VN10", "CUSTOM", 90),
            ("VN11", "3002653", 110),
        ]:
            connection.execute(
                text("INSERT INTO opitemrece (vn, icode, sum_price) VALUES (:vn, :icode, :price)"),
                dict(vn=vn, icode=icode, price=price),
            )
    yield engine
    engine.dispose()


@pytest.fixture
def client(settings, database):
    application = create_app(settings)

    def connection_override():
        with database.connect() as connection:
            yield connection

    application.dependency_overrides[get_connection] = connection_override
    with TestClient(application) as client:
        yield client


@pytest.fixture
def headers():
    return {"X-API-Key": API_KEY}


@pytest.fixture
def filters():
    return {"start_date": date(2026, 1, 1).isoformat(), "end_date": "2026-02-01", "main_dep": "001"}
