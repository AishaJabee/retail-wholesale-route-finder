"""Domain-level repository exceptions independent of HTTP transport."""

from __future__ import annotations


class RepositoryError(Exception):
    """Base repository exception."""


class EntityNotFoundError(RepositoryError):
    """Raised when a requested record does not exist."""


class DuplicateEntityError(RepositoryError):
    """Raised when a unique constraint would be violated."""


class StateConflictError(RepositoryError):
    """Raised when a transactional state transition or stock check fails."""
