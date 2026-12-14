"""Runtime API endpoint for polling/inspecting §11.2 asynchronous operations."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import require_scopes
from app.core.database import get_db
from app.core.faults import evaluate_and_consume_fault
from app.domains.operation_service import get_operation_status_for_tenant
from app.schemas.auth import TenantContext
from app.schemas.operations import OperationResponseEnvelope

router = APIRouter(prefix="/v1/operations", tags=["Operations"])


@router.get(
    "/{operation_id}",
    operation_id="getOperationStatus",
    response_model=OperationResponseEnvelope,
)
def get_operation_status(
    operation_id: str,
    ctx: TenantContext = Depends(require_scopes("entra.operations.read")),
    db: Session = Depends(get_db),
) -> OperationResponseEnvelope:
    """Poll canonical operation status and delayed propagation completion."""
    evaluate_and_consume_fault(ctx.tenant_id, "getOperationStatus")
    return get_operation_status_for_tenant(db, ctx, operation_id)
