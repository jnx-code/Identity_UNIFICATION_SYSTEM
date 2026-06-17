"""Business logic for author management and identity resolution."""

from __future__ import annotations

import logging
from typing import Optional

from app.core.exceptions import ValidationError
from app.models.author import AuthorCreate, AuthorResponse, AuthorUpdate
from app.models.identify import IdentifyRequest, IdentifyResponse, MatchDecision
from app.services.airtable_client import AirtableClient
from app.services.matching_engine import MatchingEngine

logger = logging.getLogger(__name__)


class AuthorService:
    """Orchestrates identity resolution and author CRUD operations."""

    def __init__(
        self,
        airtable: AirtableClient | None = None,
        matching_engine: MatchingEngine | None = None,
    ) -> None:
        self.airtable = airtable or AirtableClient()
        self.matching_engine = matching_engine or MatchingEngine()

    def identify(self, request: IdentifyRequest) -> IdentifyResponse:
        """
        Resolve an incoming identity against existing author profiles.

        Decision rules:
        - confidence > 85: auto link to existing author
        - confidence 60-85: flag for manual review
        - confidence < 60: create new author
        """
        logger.info(
            "Identifying identity from %s: name=%s email=%s phone=%s instagram=%s",
            request.source,
            request.name,
            request.email or "(empty)",
            request.phone or "(empty)",
            request.instagram or "(empty)",
        )

        # Search for potential matches in Airtable
        candidates = self.airtable.search_authors(
            email=request.email or None,
            phone=request.phone or None,
            instagram=request.instagram or None,
        )

        # If no direct hits, evaluate against all authors for fuzzy matching
        if not candidates:
            candidates = self.airtable.list_authors()

        best_match = self.matching_engine.find_best_match(request, candidates)

        if best_match is None:
            return self._create_new_author_response(request, confidence=0.0)

        decision = best_match.decision
        author_id: Optional[str] = None
        matched = False
        message: Optional[str] = None

        if decision == MatchDecision.AUTO_LINK:
            matched = True
            author_id = best_match.author.author_id
            message = f"Auto-linked to author {author_id} with {best_match.confidence}% confidence"
            logger.info(message)

        elif decision == MatchDecision.MANUAL_REVIEW:
            matched = True
            author_id = best_match.author.author_id
            message = f"Manual review required. Best candidate: {author_id} ({best_match.confidence}%)"
            self._queue_manual_review(request, best_match.confidence, author_id, best_match.method)
            logger.info(message)

        else:
            # CREATE_NEW — confidence too low to link
            new_author = self._create_author_from_request(request, best_match.confidence)
            author_id = new_author.author_id
            matched = False
            message = f"Created new author {author_id} (best match confidence: {best_match.confidence}%)"
            logger.info(message)

            return IdentifyResponse(
                matched=matched,
                author_id=author_id,
                confidence=best_match.confidence,
                decision=MatchDecision.CREATE_NEW,
                method=best_match.method,
                message=message,
            )

        return IdentifyResponse(
            matched=matched,
            author_id=author_id,
            confidence=best_match.confidence,
            decision=decision,
            method=best_match.method,
            message=message,
        )

    def _create_author_from_request(
        self,
        request: IdentifyRequest,
        confidence: float,
    ) -> AuthorResponse:
        """Create a new author record from an identify request."""
        author_data = AuthorCreate(
            full_name=request.name,
            email=request.email or None,
            phone=request.phone or None,
            instagram=request.instagram or None,
            source=request.source,
            confidence_score=confidence,
            verified=False,
        )
        return self.airtable.create_author(author_data)

    def _create_new_author_response(
        self,
        request: IdentifyRequest,
        confidence: float,
    ) -> IdentifyResponse:
        """Create a brand-new author when no candidates exist."""
        new_author = self._create_author_from_request(request, confidence)
        return IdentifyResponse(
            matched=False,
            author_id=new_author.author_id,
            confidence=confidence,
            decision=MatchDecision.CREATE_NEW,
            method=self.matching_engine.compute_confidence(request, new_author),
            message=f"Created new author {new_author.author_id}",
        )

    def _queue_manual_review(
        self,
        request: IdentifyRequest,
        confidence: float,
        suggested_author_id: str,
        method: object,
    ) -> None:
        """Add identity to manual review queue in Airtable."""
        try:
            self.airtable.add_to_manual_review(
                name=request.name,
                email=request.email,
                phone=request.phone,
                instagram=request.instagram,
                source=request.source,
                confidence=confidence,
                suggested_author_id=suggested_author_id,
                method=method.model_dump() if hasattr(method, "model_dump") else {},
            )
        except Exception as exc:
            logger.warning("Failed to queue manual review: %s", exc)

    def create_author(self, author: AuthorCreate) -> AuthorResponse:
        """Create a new author via API."""
        if not author.full_name:
            raise ValidationError("full_name is required")
        return self.airtable.create_author(author)

    def list_authors(self) -> list[AuthorResponse]:
        """Return all authors."""
        return self.airtable.list_authors()

    def get_author(self, author_id: str) -> AuthorResponse:
        """Return a single author by ID."""
        return self.airtable.get_author_by_id(author_id)

    def update_author(self, author_id: str, update: AuthorUpdate) -> AuthorResponse:
        """Update an existing author."""
        return self.airtable.update_author(author_id, update)


def get_author_service() -> AuthorService:
    """Factory for FastAPI dependency injection."""
    return AuthorService()
