"""Investigation API endpoints for autonomous execution, evidence verification, and reporting."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from app.core.exceptions import InvestigationNotFoundException
from app.investigation.orchestrator import InvestigationOrchestrator
from app.schemas.investigation import (
    CreateInvestigationRequest,
    InvestigationDetailResponse,
    InvestigationReportResponse,
    InvestigationSummaryResponse,
)

router = APIRouter(tags=["Investigation & Verification"])


def get_investigation_orchestrator() -> InvestigationOrchestrator:
    """Dependency provider for InvestigationOrchestrator."""
    return InvestigationOrchestrator()


@router.post(
    "/datasets/{dataset_id}/investigations",
    response_model=InvestigationDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start Autonomous Investigation",
    description="Compile or validate an investigation plan, execute analytical steps, verify findings, and build report.",
)
async def create_investigation(
    dataset_id: str,
    request: CreateInvestigationRequest,
    orchestrator: InvestigationOrchestrator = Depends(get_investigation_orchestrator),
) -> InvestigationDetailResponse:
    """Initiate and synchronously execute an autonomous data investigation."""
    record = await orchestrator.run_investigation(
        dataset_id=dataset_id,
        question=request.question,
        plan=request.plan,
    )
    return InvestigationDetailResponse(success=True, investigation=record)


@router.get(
    "/investigations/{investigation_id}",
    response_model=InvestigationDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Investigation Details",
    description="Retrieve the complete investigation record, step telemetry, evidence, and findings.",
)
def get_investigation(
    investigation_id: str,
    orchestrator: InvestigationOrchestrator = Depends(get_investigation_orchestrator),
) -> InvestigationDetailResponse:
    """Retrieve an existing investigation record by its ID."""
    record = orchestrator.get_investigation(investigation_id)
    return InvestigationDetailResponse(success=True, investigation=record)


@router.get(
    "/investigations/{investigation_id}/report",
    response_model=InvestigationReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Investigation Report",
    description="Retrieve the structured, evidence-grounded final report of an investigation.",
)
def get_investigation_report(
    investigation_id: str,
    orchestrator: InvestigationOrchestrator = Depends(get_investigation_orchestrator),
) -> InvestigationReportResponse:
    """Retrieve the generated investigation report."""
    record = orchestrator.get_investigation(investigation_id)
    if not record.report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report not available for investigation '{investigation_id}' (status: {record.status.value}).",
        )
    return InvestigationReportResponse(success=True, report=record.report)


@router.get(
    "/datasets/{dataset_id}/investigations",
    response_model=List[InvestigationSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List Investigations for Dataset",
    description="List all historical investigations executed on a specific dataset.",
)
def list_dataset_investigations(
    dataset_id: str,
    orchestrator: InvestigationOrchestrator = Depends(get_investigation_orchestrator),
) -> List[InvestigationSummaryResponse]:
    """List historical investigations for the specified dataset."""
    records = orchestrator.list_investigations_for_dataset(dataset_id)
    return [
        InvestigationSummaryResponse(
            investigation_id=r.investigation_id,
            dataset_id=r.dataset_id,
            question=r.question,
            status=r.status,
            created_at=r.created_at,
            completed_at=r.completed_at,
            step_count=len(r.plan.steps),
            completed_steps=len([s for s in r.step_records if s.status.value == "completed"]),
            finding_count=len([f for f in r.findings if f.verification_status.value in ("verified", "partially_verified")]),
        )
        for r in records
    ]
