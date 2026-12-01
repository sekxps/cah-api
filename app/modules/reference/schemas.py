from pydantic import BaseModel


class Department(BaseModel):
    code: str
    name: str


class DepartmentsResponse(BaseModel):
    row_count: int
    data: list[Department]
