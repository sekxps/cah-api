from pydantic import BaseModel


class ServiceInfo(BaseModel):
    name: str
    version: str
    docs_url: str = "/docs"
    api_url: str = "/api/v1"
    modules_url: str = "/api/v1/modules"


class EndpointInfo(BaseModel):
    method: str
    path: str
    summary: str


class ModuleInfo(BaseModel):
    id: str
    name: str
    description: str
    endpoints: list[EndpointInfo]


class ModulesResponse(BaseModel):
    row_count: int
    data: list[ModuleInfo]
