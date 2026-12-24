"""The reviewed concerns about axioms. Read only: rows come from the registry file."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from dem.api import DemServices
from webapi.deps import dem_services
from webapi.schemas import AxiomConcernOut

router = APIRouter(tags=["axiom-concerns"])


@router.get("/axiom-concerns", response_model=list[AxiomConcernOut])
def list_axiom_concerns(
    dem: DemServices = Depends(dem_services, scope="function"),
) -> list[AxiomConcernOut]:
    return [
        AxiomConcernOut.model_validate(concern, from_attributes=True)
        for concern in dem.axiom_concerns.list_active()
    ]
