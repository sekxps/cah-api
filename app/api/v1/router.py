from dataclasses import dataclass

from fastapi import APIRouter, Depends, Request
from fastapi.routing import APIRoute

from app.api.schemas import EndpointInfo, ModuleInfo, ModulesResponse, ServiceInfo
from app.core.security import require_api_key
from app.modules.ipd.router import router as ipd_router
from app.modules.pharmacy.router import router as pharmacy_router
from app.modules.reference.router import router as reference_router
from app.modules.thai_medicine.router import router as thai_medicine_router
from app.modules.thai_medicine.router_v2 import router as thai_medicine_v2_router


@dataclass(frozen=True)
class ModuleRegistration:
    id: str
    name: str
    description: str
    router: APIRouter
    v2_router: APIRouter | None = None


# Register each implemented module here; the catalog uses this same registry.
MODULES = (
    ModuleRegistration(
        id="reference",
        name="Reference Data",
        description="Departments and reference data shared across the hospital.",
        router=reference_router,
    ),
    ModuleRegistration(
        id="thai-medicine",
        name="Thai Traditional Medicine",
        description="Procedure activity, billing allocation, copay, and exclusions.",
        router=thai_medicine_router,
        v2_router=thai_medicine_v2_router,
    ),
    ModuleRegistration(
        id="pharmacy",
        name="Pharmacy",
        description="Medication dispensing reports and prescriber category totals.",
        router=pharmacy_router,
    ),
    ModuleRegistration(
        id="ipd",
        name="Inpatient Care",
        description="Inpatient discharge and bed occupancy indicators by month and coverage.",
        router=ipd_router,
    ),
)

router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_api_key)])
v2_reports_router = APIRouter(prefix="/api/v2", dependencies=[Depends(require_api_key)])


@router.get(
    "", response_model=ServiceInfo, tags=["API Directory"], summary="Get API version information"
)
def api_info(request: Request) -> ServiceInfo:
    return ServiceInfo(name=request.app.title, version=request.app.version)


@router.get(
    "/modules",
    response_model=ModulesResponse,
    tags=["API Directory"],
    summary="List available modules and endpoints",
)
def modules() -> ModulesResponse:
    data = [
        ModuleInfo(
            id=module.id,
            name=module.name,
            description=module.description,
            endpoints=[
                EndpointInfo(
                    method=method,
                    path=api_prefix + route.path,
                    summary=route.summary or route.name,
                )
                for api_prefix, module_router in (
                    (router.prefix, module.router),
                    (v2_reports_router.prefix, module.v2_router),
                )
                if module_router is not None
                for route in module_router.routes
                if isinstance(route, APIRoute) and route.include_in_schema
                for method in sorted(route.methods)
            ],
        )
        for module in MODULES
    ]
    return ModulesResponse(row_count=len(data), data=data)


for module in MODULES:
    router.include_router(module.router)
    if module.v2_router is not None:
        v2_reports_router.include_router(module.v2_router)
