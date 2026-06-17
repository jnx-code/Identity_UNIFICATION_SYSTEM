"""Identity identification endpoint."""

import logging

from fastapi import APIRouter, Depends

from app.models.identify import IdentifyRequest, IdentifyResponse
from app.services.author_service import AuthorService, get_author_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Identity"])


@router.post(
    "/identify",
    response_model=IdentifyResponse,
    summary="Identify and unify a user identity",
    description=(
        "Matches incoming identity signals (email, phone, name, Instagram) "
        "against existing author profiles using weighted confidence scoring."
    ),
)
async def identify_user(
    request: IdentifyRequest,
    service: AuthorService = Depends(get_author_service),
) -> IdentifyResponse:
    """Resolve whether an identity belongs to an existing author profile."""
    logger.info("POST /api/identify from source=%s", request.source)
    return service.identify(request)
