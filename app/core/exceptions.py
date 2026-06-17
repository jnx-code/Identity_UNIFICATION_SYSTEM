"""Custom application exceptions."""

from typing import Any


class AppException(Exception):
    """Base application exception."""

    def __init__(self, message: str, status_code: int = 500, details: Any = None) -> None:
        self.message = message
        self.status_code = status_code
        self.details = details
        super().__init__(message)


class AirtableError(AppException):
    """Raised when Airtable operations fail."""

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(message, status_code=502, details=details)


class GeminiError(AppException):
    """Raised when Gemini operations fail."""

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(message, status_code=502, details=details)


class AuthorNotFoundError(AppException):
    """Raised when an author cannot be found."""

    def __init__(self, author_id: str) -> None:
        super().__init__(
            message=f"Author '{author_id}' not found",
            status_code=404,
            details={"author_id": author_id},
        )


class ValidationError(AppException):
    """Raised for business validation failures."""

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(message, status_code=422, details=details)
