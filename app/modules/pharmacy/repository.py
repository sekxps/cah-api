from importlib.resources import files

from sqlalchemy import Connection, text

from app.common.schemas import DateRangeFilters
from app.modules.pharmacy.schemas import HerbalMedicineRow

HERBAL_MEDICINES_SQL = text(
    files("app.modules.pharmacy").joinpath("sql/herbal_medicines.sql").read_text(encoding="utf-8")
)
# Match the hospital's physician license marker (Thai character U+0E27).
PHYSICIAN_LICENSE_PREFIX = "\u0e27%"


def get_herbal_medicines(
    connection: Connection, filters: DateRangeFilters
) -> list[HerbalMedicineRow]:
    parameters = {
        **filters.model_dump(),
        "physician_license_prefix": PHYSICIAN_LICENSE_PREFIX,
    }
    rows = connection.execute(HERBAL_MEDICINES_SQL, parameters).mappings().all()
    return [HerbalMedicineRow.model_validate(row) for row in rows]
