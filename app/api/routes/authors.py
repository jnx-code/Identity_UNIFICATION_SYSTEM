"""Author CRUD endpoints."""

import logging
from typing import List

from fastapi import APIRouter, Depends

from app.models.author import AuthorCreate, AuthorResponse
from app.services.author_service import AuthorService, get_author_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Authors"])


@router.post(
    "/create-author",
    response_model=AuthorResponse,
    status_code=201,
    summary="Create a new author profile",
)
async def create_author(
    author: AuthorCreate,
    service: AuthorService = Depends(get_author_service),
) -> AuthorResponse:
    """Create a new author record in Airtable."""
    logger.info("POST /api/create-author name=%s source=%s", author.full_name, author.source)
    return service.create_author(author)


@router.get(
    "/authors",
    response_model=List[AuthorResponse],
    summary="List all author profiles",
)
async def list_authors(
    service: AuthorService = Depends(get_author_service),
) -> List[AuthorResponse]:
    """Return all author profiles stored in Airtable."""
    logger.info("GET /api/authors")
    return service.list_authors()


@router.get(
    "/author/{author_id}",
    response_model=AuthorResponse,
    summary="Get a single author by ID",
)
async def get_author(
    author_id: str,
    service: AuthorService = Depends(get_author_service),
) -> AuthorResponse:
    """Return a single author profile by author_id."""
    logger.info("GET /api/author/%s", author_id)
    return service.get_author(author_id)
