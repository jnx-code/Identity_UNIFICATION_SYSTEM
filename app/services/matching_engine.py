"""Identity matching engine using RapidFuzz and weighted confidence scoring."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Optional

from rapidfuzz import fuzz

from app.config import Settings, get_settings
from app.models.author import AuthorResponse
from app.models.identify import IdentifyRequest, MatchDecision, MatchMethod
from app.services.gemini_client import GeminiClient

logger = logging.getLogger(__name__)


@dataclass
class MatchResult:
    """Full match evaluation against a candidate author."""

    author: AuthorResponse
    confidence: float
    method: MatchMethod
    decision: MatchDecision


class MatchingEngine:
    """Computes weighted confidence scores across identity signals."""

    def __init__(
        self,
        settings: Settings | None = None,
        gemini_client: GeminiClient | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.gemini_client = gemini_client or GeminiClient(settings=self.settings)

    @staticmethod
    def normalize_phone(phone: Optional[str]) -> str:
        """Strip non-digit characters for phone comparison."""
        if not phone:
            return ""
        return re.sub(r"\D", "", phone)

    @staticmethod
    def normalize_email(email: Optional[str]) -> str:
        if not email:
            return ""
        return email.strip().lower()

    @staticmethod
    def normalize_instagram(handle: Optional[str]) -> str:
        if not handle:
            return ""
        return handle.lstrip("@").lower()

    def score_email(self, incoming: str, candidate: Optional[str]) -> tuple[bool, float]:
        """Exact email match returns 100, otherwise 0."""
        inc = self.normalize_email(incoming)
        cand = self.normalize_email(candidate)
        if not inc or not cand:
            return False, 0.0
        matched = inc == cand
        return matched, 100.0 if matched else 0.0

    def score_phone(self, incoming: str, candidate: Optional[str]) -> tuple[bool, float]:
        """Normalized phone match returns 100, otherwise 0."""
        inc = self.normalize_phone(incoming)
        cand = self.normalize_phone(candidate)
        if not inc or not cand:
            return False, 0.0

        # Compare last 10 digits to handle country code variations
        inc_tail = inc[-10:] if len(inc) >= 10 else inc
        cand_tail = cand[-10:] if len(cand) >= 10 else cand
        matched = inc_tail == cand_tail and len(inc_tail) >= 7
        return matched, 100.0 if matched else 0.0

    def score_name(self, incoming: str, candidate: Optional[str]) -> float:
        """RapidFuzz token_sort_ratio for fuzzy name matching."""
        if not incoming or not candidate:
            return 0.0
        return float(fuzz.token_sort_ratio(incoming, candidate))

    def score_instagram(
        self,
        incoming_name: str,
        incoming_instagram: str,
        candidate_name: Optional[str],
        candidate_instagram: Optional[str],
    ) -> float:
        """
        Score Instagram similarity using exact handle match or Gemini inference.
        """
        inc_handle = self.normalize_instagram(incoming_instagram)
        cand_handle = self.normalize_instagram(candidate_instagram)

        # Exact handle match
        if inc_handle and cand_handle and inc_handle == cand_handle:
            return 100.0

        # Fuzzy handle similarity as baseline
        handle_score = 0.0
        if inc_handle and cand_handle:
            handle_score = float(fuzz.ratio(inc_handle, cand_handle))

        # Use Gemini when we have a name and at least one instagram handle
        name_for_ai = candidate_name or incoming_name
        handle_for_ai = inc_handle or cand_handle

        if not name_for_ai or not handle_for_ai:
            return handle_score

        try:
            ai_result = self.gemini_client.match_instagram_identity(name_for_ai, handle_for_ai)
            ai_confidence = float(ai_result.get("confidence", 0))
            # Blend fuzzy handle score with AI confidence
            return max(handle_score, ai_confidence)
        except Exception as exc:
            logger.warning("Gemini instagram scoring failed, using fuzzy fallback: %s", exc)
            return handle_score

    def compute_confidence(
        self,
        request: IdentifyRequest,
        author: AuthorResponse,
    ) -> MatchMethod:
        """Calculate individual signal scores for a candidate author."""
        email_match, email_score = self.score_email(request.email, author.email)
        phone_match, phone_score = self.score_phone(request.phone, author.phone)
        name_score = self.score_name(request.name, author.full_name)
        instagram_score = self.score_instagram(
            request.name,
            request.instagram,
            author.full_name,
            author.instagram,
        )

        return MatchMethod(
            email_match=email_match,
            phone_match=phone_match,
            name_similarity=round(name_score, 2),
            instagram_similarity=round(instagram_score, 2),
        )

    def weighted_confidence(self, method: MatchMethod) -> float:
        """Apply configured weights to produce final confidence score."""
        email_score = 100.0 if method.email_match else 0.0
        phone_score = 100.0 if method.phone_match else 0.0

        total = (
            email_score * self.settings.weight_email
            + phone_score * self.settings.weight_phone
            + method.name_similarity * self.settings.weight_name
            + method.instagram_similarity * self.settings.weight_instagram
        )
        return round(total, 2)

    def determine_decision(self, confidence: float) -> MatchDecision:
        """Map confidence score to resolution decision."""
        if confidence > self.settings.auto_link_threshold:
            return MatchDecision.AUTO_LINK
        if confidence >= self.settings.manual_review_threshold:
            return MatchDecision.MANUAL_REVIEW
        return MatchDecision.CREATE_NEW

    def find_best_match(
        self,
        request: IdentifyRequest,
        candidates: list[AuthorResponse],
    ) -> Optional[MatchResult]:
        """Evaluate all candidates and return the highest-confidence match."""
        if not candidates:
            return None

        best: Optional[MatchResult] = None

        for author in candidates:
            method = self.compute_confidence(request, author)
            confidence = self.weighted_confidence(method)
            decision = self.determine_decision(confidence)

            result = MatchResult(
                author=author,
                confidence=confidence,
                method=method,
                decision=decision,
            )

            if best is None or result.confidence > best.confidence:
                best = result

        return best
