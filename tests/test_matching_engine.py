"""Unit tests for the matching engine."""

from unittest.mock import MagicMock, patch

import pytest

from app.config import Settings
from app.models.author import AuthorResponse
from app.models.identify import IdentifyRequest, MatchDecision
from app.services.matching_engine import MatchingEngine


@pytest.fixture
def settings() -> Settings:
    return Settings(
        gemini_api_key="test-key",
        weight_email=0.4,
        weight_phone=0.3,
        weight_name=0.2,
        weight_instagram=0.1,
        auto_link_threshold=85.0,
        manual_review_threshold=60.0,
    )


@pytest.fixture
def engine(settings: Settings) -> MatchingEngine:
    mock_gemini = MagicMock()
    mock_gemini.match_instagram_identity.return_value = {
        "match": True,
        "confidence": 78,
        "reason": "Similar username",
    }
    return MatchingEngine(settings=settings, gemini_client=mock_gemini)


@pytest.fixture
def sara_author() -> AuthorResponse:
    return AuthorResponse(
        author_id="A001",
        full_name="Sara Johnson",
        email="sara.johnson@gmail.com",
        phone="+919876543210",
        instagram="sarapoetry23",
        source="email",
        confidence_score=100.0,
        verified=True,
    )


class TestPhoneNormalization:
    def test_strips_formatting(self, engine: MatchingEngine) -> None:
        matched, score = engine.score_phone("+91 9876543210", "+919876543210")
        assert matched is True
        assert score == 100.0

    def test_no_match(self, engine: MatchingEngine) -> None:
        matched, score = engine.score_phone("+919876543210", "+919999999999")
        assert matched is False
        assert score == 0.0


class TestEmailMatching:
    def test_exact_match_case_insensitive(self, engine: MatchingEngine) -> None:
        matched, score = engine.score_email("Sara.Johnson@Gmail.com", "sara.johnson@gmail.com")
        assert matched is True
        assert score == 100.0

    def test_no_match(self, engine: MatchingEngine) -> None:
        matched, score = engine.score_email("other@gmail.com", "sara.johnson@gmail.com")
        assert matched is False
        assert score == 0.0


class TestNameMatching:
    def test_fuzzy_name_similarity(self, engine: MatchingEngine) -> None:
        score = engine.score_name("Sara J", "Sara Johnson")
        assert score >= 65

    def test_empty_name(self, engine: MatchingEngine) -> None:
        assert engine.score_name("", "Sara Johnson") == 0.0


class TestWeightedConfidence:
    def test_phone_and_name_match(self, engine: MatchingEngine, sara_author: AuthorResponse) -> None:
        request = IdentifyRequest(
            name="Sara J",
            email="",
            phone="+919876543210",
            instagram="@sarapoetry23",
            source="instagram",
        )
        method = engine.compute_confidence(request, sara_author)
        confidence = engine.weighted_confidence(method)

        assert method.phone_match is True
        assert method.name_similarity >= 65
        assert method.instagram_similarity == 100.0
        # phone(30) + name(~13.3) + instagram(10) ≈ 53
        assert confidence >= 50

    def test_email_exact_match_gives_high_confidence(
        self, engine: MatchingEngine, sara_author: AuthorResponse
    ) -> None:
        request = IdentifyRequest(
            name="Unknown",
            email="sara.johnson@gmail.com",
            phone="",
            instagram="",
            source="email",
        )
        method = engine.compute_confidence(request, sara_author)
        confidence = engine.weighted_confidence(method)

        assert method.email_match is True
        assert confidence >= 40.0  # Email contributes 40%; name may add partial score


class TestDecisionRules:
    def test_auto_link_above_85(self, engine: MatchingEngine) -> None:
        assert engine.determine_decision(92.0) == MatchDecision.AUTO_LINK

    def test_manual_review_60_to_85(self, engine: MatchingEngine) -> None:
        assert engine.determine_decision(75.0) == MatchDecision.MANUAL_REVIEW
        assert engine.determine_decision(60.0) == MatchDecision.MANUAL_REVIEW

    def test_create_new_below_60(self, engine: MatchingEngine) -> None:
        assert engine.determine_decision(45.0) == MatchDecision.CREATE_NEW


class TestFindBestMatch:
    def test_returns_highest_confidence(
        self, engine: MatchingEngine, sara_author: AuthorResponse
    ) -> None:
        other = AuthorResponse(
            author_id="A002",
            full_name="John Doe",
            email="john@example.com",
            phone="+911111111111",
            instagram="johndoe",
            source="dashboard",
        )
        request = IdentifyRequest(
            name="Sara J",
            email="",
            phone="+919876543210",
            instagram="@sarapoetry23",
            source="whatsapp",
        )
        result = engine.find_best_match(request, [other, sara_author])
        assert result is not None
        assert result.author.author_id == "A001"

    def test_no_candidates(self, engine: MatchingEngine) -> None:
        request = IdentifyRequest(
            name="Test",
            email="test@test.com",
            phone="",
            instagram="",
            source="email",
        )
        assert engine.find_best_match(request, []) is None
