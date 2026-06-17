"""API integration tests using FastAPI TestClient."""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.author import AuthorResponse
from app.models.identify import IdentifyResponse, MatchDecision, MatchMethod
from app.services.author_service import get_author_service


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def mock_service() -> MagicMock:
    service = MagicMock()
    app.dependency_overrides[get_author_service] = lambda: service
    yield service
    app.dependency_overrides.clear()


class TestHealthEndpoint:
    def test_health_check(self, client: TestClient) -> None:
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"


class TestIdentifyEndpoint:
    def test_identify_success(self, client: TestClient, mock_service: MagicMock) -> None:
        mock_service.identify.return_value = IdentifyResponse(
            matched=True,
            author_id="A001",
            confidence=92.0,
            decision=MatchDecision.AUTO_LINK,
            method=MatchMethod(
                email_match=False,
                phone_match=True,
                name_similarity=82.0,
                instagram_similarity=78.0,
            ),
            message="Auto-linked to author A001",
        )

        response = client.post(
            "/api/identify",
            json={
                "name": "Sara J",
                "email": "",
                "phone": "+919876543210",
                "instagram": "@sarapoetry23",
                "source": "instagram",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["matched"] is True
        assert data["author_id"] == "A001"
        assert data["confidence"] == 92.0
        assert data["method"]["phone_match"] is True

    def test_identify_validation_error(self, client: TestClient) -> None:
        response = client.post("/api/identify", json={"name": "", "source": "email"})
        assert response.status_code == 422


class TestAuthorsEndpoint:
    def test_list_authors(self, client: TestClient, mock_service: MagicMock) -> None:
        mock_service.list_authors.return_value = [
            AuthorResponse(
                author_id="A001",
                full_name="Sara Johnson",
                email="sara.johnson@gmail.com",
                source="email",
            )
        ]

        response = client.get("/api/authors")
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["author_id"] == "A001"

    def test_create_author(self, client: TestClient, mock_service: MagicMock) -> None:
        mock_service.create_author.return_value = AuthorResponse(
            author_id="A002",
            full_name="New Author",
            source="dashboard",
        )

        response = client.post(
            "/api/create-author",
            json={
                "full_name": "New Author",
                "source": "dashboard",
            },
        )

        assert response.status_code == 201
        assert response.json()["author_id"] == "A002"

    def test_get_author(self, client: TestClient, mock_service: MagicMock) -> None:
        mock_service.get_author.return_value = AuthorResponse(
            author_id="A001",
            full_name="Sara Johnson",
            source="email",
        )

        response = client.get("/api/author/A001")
        assert response.status_code == 200
        assert response.json()["full_name"] == "Sara Johnson"
