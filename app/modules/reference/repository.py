from sqlalchemy import Connection, text

from app.modules.reference.schemas import Department

DEPARTMENTS_SQL = text("""
    SELECT depcode AS code, COALESCE(department, '') AS name
    FROM kskdepartment
    WHERE depcode IS NOT NULL
    ORDER BY depcode
""")


def get_departments(connection: Connection) -> list[Department]:
    rows = connection.execute(DEPARTMENTS_SQL).mappings().all()
    return [Department.model_validate(row) for row in rows]
