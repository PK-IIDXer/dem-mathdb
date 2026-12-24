from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from dem.api import DemServices
from dem.db.models.theorem import Theorem
from dem.services.system_tags import HIDDEN_THEOREM_TAGS
from webapi.deps import dem_services
from webapi.pagination import Cursor, decode_cursor, encode_cursor
from webapi.schemas import (
    WhatIfAxiomOut,
    WhatIfAxiomsOut,
    WhatIfTheoremCountsOut,
    WhatIfTheoremOut,
)
from webapi.theorem_output import theorem_outputs

router = APIRouter(tags=["what-if"])

MAX_WITHOUT = 50
DEFAULT_LIMIT = 50


@router.get("/what-if/axioms", response_model=WhatIfAxiomsOut)
def what_if_without_axioms(
    without: Annotated[list[str], Query(max_length=MAX_WITHOUT)] = [],
    direct_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=500)] = DEFAULT_LIMIT,
    cursor: Cursor = None,
    dem: DemServices = Depends(dem_services, scope="function"),
) -> WhatIfAxiomsOut:
    after = decode_cursor(cursor) if cursor is not None else 0
    result = dem.what_if.without_axioms(without, hidden_tags=HIDDEN_THEOREM_TAGS)
    rows = [
        row for row in result.affected
        if row.theorem_id > after and (row.cites_directly or not direct_only)
    ]
    page = rows[:limit]
    next_cursor = encode_cursor(page[-1].theorem_id) if len(rows) > limit else None

    theorems = []
    if page:
        by_id = {
            theorem.id: theorem
            for theorem in dem.session.scalars(
                select(Theorem).where(Theorem.id.in_([row.theorem_id for row in page]))
            )
        }
        theorems = theorem_outputs(dem.session, [by_id[row.theorem_id] for row in page])
    public_ids = {axiom.id: axiom.public_id for axiom in result.without}
    return WhatIfAxiomsOut(
        without=[
            WhatIfAxiomOut(
                public_id=axiom.public_id,
                name=axiom.name,
                namespace_name=axiom.namespace.name,
            )
            for axiom in result.without
        ],
        direct_only=direct_only,
        verified_proof_count=result.verified_proof_count,
        affected_proof_count=result.affected_proof_count,
        theorem_counts=WhatIfTheoremCountsOut(
            all_proofs=result.all_proofs_count,
            some_proofs=result.some_proofs_count,
            none=result.none_count,
        ),
        direct_theorem_count=result.direct_theorem_count,
        items=[
            WhatIfTheoremOut(
                theorem=theorem,
                impact=row.impact,
                citation="direct" if row.cites_directly else "indirect",
                direct_axiom_public_ids=[public_ids[i] for i in row.direct_axiom_ids],
                indirect_axiom_public_ids=[public_ids[i] for i in row.indirect_axiom_ids],
                verified_proof_count=row.verified_proof_count,
                affected_proof_count=row.affected_proof_count,
            )
            for theorem, row in zip(theorems, page, strict=True)
        ],
        next_cursor=next_cursor,
    )
