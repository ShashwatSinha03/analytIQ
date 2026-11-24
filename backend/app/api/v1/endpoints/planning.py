"""API endpoint for AI question understanding and analytical investigation planning."""

from fastapi import APIRouter, Depends, status
from app.planning.planner import InvestigationPlanner
from app.schemas.planning import PlanningRequest, PlanningResponse

router = APIRouter(prefix="/datasets/{dataset_id}", tags=["Planning & Investigation"])


def get_investigation_planner() -> InvestigationPlanner:
    """Dependency provider for InvestigationPlanner."""
    return InvestigationPlanner()


@router.post(
    "/plan",
    response_model=PlanningResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate Analytical Investigation Plan",
    description=(
        "Translate a natural language analytical question into a structured, validated, "
        "machine-executable investigation plan without executing it."
    ),
)
async def generate_investigation_plan(
    dataset_id: str,
    request: PlanningRequest,
    planner: InvestigationPlanner = Depends(get_investigation_planner),
) -> PlanningResponse:
    """Analyze an analytical question, detect intent, resolve column mappings, and generate a validated plan."""
    return await planner.generate_plan(dataset_id=dataset_id, question=request.question)
