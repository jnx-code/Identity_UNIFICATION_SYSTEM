"""Airtable REST API client for author records."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from app.config import Settings, get_settings
from app.core.exceptions import AirtableError, AuthorNotFoundError
from app.models.author import AuthorCreate, AuthorResponse, AuthorUpdate

logger = logging.getLogger(__name__)

AIRTABLE_API_BASE = "https://api.airtable.com/v0"


class AirtableClient:
    """Thin wrapper around the Airtable REST API."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._headers = {
            "Authorization": f"Bearer {self.settings.airtable_api_key}",
            "Content-Type": "application/json",
        }

    def _table_url(self, table_name: str) -> str:
        return f"{AIRTABLE_API_BASE}/{self.settings.airtable_base_id}/{table_name}"

    def _request(
        self,
        method: str,
        url: str,
        *,
        params: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        if not self.settings.airtable_api_key or not self.settings.airtable_base_id:
            raise AirtableError("Airtable credentials are not configured")

        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.request(
                    method,
                    url,
                    headers=self._headers,
                    params=params,
                    json=json_body,
                )
                response.raise_for_status()
                return response.json() if response.content else {}
        except httpx.HTTPStatusError as exc:
            logger.error("Airtable HTTP error: %s - %s", exc.response.status_code, exc.response.text)
            raise AirtableError(
                f"Airtable request failed: {exc.response.status_code}",
                details=exc.response.text,
            ) from exc
        except httpx.RequestError as exc:
            logger.exception("Airtable connection error")
            raise AirtableError(f"Airtable connection failed: {exc}") from exc

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _record_to_author(record: dict[str, Any]) -> AuthorResponse:
        fields = record.get("fields", {})
        return AuthorResponse(
            author_id=str(fields.get("author_id", "")),
            full_name=str(fields.get("full_name", "")),
            email=fields.get("email") or None,
            phone=fields.get("phone") or None,
            instagram=fields.get("instagram") or None,
            source=str(fields.get("source", "")),
            confidence_score=fields.get("confidence_score"),
            verified=bool(fields.get("verified", False)),
            created_at=fields.get("created_at"),
            updated_at=fields.get("updated_at"),
            airtable_record_id=record.get("id"),
        )

    @staticmethod
    def _author_to_fields(author: AuthorCreate | AuthorUpdate, *, is_create: bool = False) -> dict[str, Any]:
        data = author.model_dump(exclude_none=True)
        fields: dict[str, Any] = {}

        field_map = {
            "full_name": "full_name",
            "email": "email",
            "phone": "phone",
            "instagram": "instagram",
            "source": "source",
            "confidence_score": "confidence_score",
            "verified": "verified",
        }

        for model_key, airtable_key in field_map.items():
            if model_key in data:
                fields[airtable_key] = data[model_key]

        if is_create:
            fields.setdefault("verified", False)
            fields["created_at"] = AirtableClient._now_iso()
            fields["updated_at"] = fields["created_at"]

        if not is_create and fields:
            fields["updated_at"] = AirtableClient._now_iso()

        return fields

    def list_authors(self, max_records: int = 100) -> list[AuthorResponse]:
        """Fetch all author records from Airtable."""
        url = self._table_url(self.settings.airtable_authors_table)
        params: dict[str, Any] = {"pageSize": min(max_records, 100)}
        authors: list[AuthorResponse] = []

        while True:
            payload = self._request("GET", url, params=params)
            for record in payload.get("records", []):
                authors.append(self._record_to_author(record))

            offset = payload.get("offset")
            if not offset or len(authors) >= max_records:
                break
            params["offset"] = offset

        return authors[:max_records]

    def get_author_by_id(self, author_id: str) -> AuthorResponse:
        """Find a single author by author_id field."""
        url = self._table_url(self.settings.airtable_authors_table)
        formula = f"{{author_id}}='{author_id}'"
        payload = self._request("GET", url, params={"filterByFormula": formula, "maxRecords": 1})
        records = payload.get("records", [])

        if not records:
            raise AuthorNotFoundError(author_id)

        return self._record_to_author(records[0])

    def search_authors(
        self,
        *,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        instagram: Optional[str] = None,
    ) -> list[AuthorResponse]:
        """Search authors by email, phone, or instagram."""
        conditions: list[str] = []

        if email:
            conditions.append(f"LOWER({{email}})=LOWER('{email}')")
        if phone:
            normalized = "".join(c for c in phone if c.isdigit())
            if normalized:
                conditions.append(f"FIND('{normalized[-10:]}', SUBSTITUTE(SUBSTITUTE(SUBSTITUTE({{phone}}, ' ', ''), '-', ''), '+', ''))")
        if instagram:
            handle = instagram.lstrip("@").lower()
            conditions.append(f"LOWER({{instagram}})=LOWER('{handle}')")

        if not conditions:
            return self.list_authors()

        formula = f"OR({','.join(conditions)})" if len(conditions) > 1 else conditions[0]
        url = self._table_url(self.settings.airtable_authors_table)
        payload = self._request("GET", url, params={"filterByFormula": formula})
        return [self._record_to_author(r) for r in payload.get("records", [])]

    def generate_author_id(self) -> str:
        """Generate the next sequential author ID (A001, A002, ...)."""
        authors = self.list_authors(max_records=1000)
        max_num = 0
        for author in authors:
            author_id = author.author_id
            if author_id.startswith("A") and author_id[1:].isdigit():
                max_num = max(max_num, int(author_id[1:]))

        return f"A{max_num + 1:03d}"

    def create_author(self, author: AuthorCreate, author_id: Optional[str] = None) -> AuthorResponse:
        """Insert a new author record."""
        assigned_id = author_id or self.generate_author_id()
        fields = self._author_to_fields(author, is_create=True)
        fields["author_id"] = assigned_id

        url = self._table_url(self.settings.airtable_authors_table)
        payload = self._request("POST", url, json_body={"fields": fields, "typecast": True})
        logger.info("Created author %s in Airtable", assigned_id)
        return self._record_to_author(payload)

    def update_author(self, author_id: str, update: AuthorUpdate) -> AuthorResponse:
        """Update an existing author by author_id."""
        existing = self.get_author_by_id(author_id)
        if not existing.airtable_record_id:
            raise AirtableError(f"Missing Airtable record ID for author {author_id}")

        fields = self._author_to_fields(update, is_create=False)
        url = f"{self._table_url(self.settings.airtable_authors_table)}/{existing.airtable_record_id}"
        payload = self._request("PATCH", url, json_body={"fields": fields, "typecast": True})
        logger.info("Updated author %s in Airtable", author_id)
        return self._record_to_author(payload)

    def add_to_manual_review(
        self,
        *,
        name: str,
        email: str,
        phone: str,
        instagram: str,
        source: str,
        confidence: float,
        suggested_author_id: Optional[str],
        method: dict[str, Any],
    ) -> dict[str, Any]:
        """Queue an identity for manual review."""
        fields = {
            "name": name,
            "email": email or None,
            "phone": phone or None,
            "instagram": instagram or None,
            "source": source,
            "confidence_score": confidence,
            "suggested_author_id": suggested_author_id,
            "method_json": str(method),
            "status": "pending",
            "created_at": self._now_iso(),
        }
        url = self._table_url(self.settings.airtable_manual_review_table)
        return self._request("POST", url, json_body={"fields": fields, "typecast": True})


def get_airtable_client() -> AirtableClient:
    """Factory for dependency injection."""
    return AirtableClient()
