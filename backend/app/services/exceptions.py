"""Domain errors raised by service-layer authorization and validation."""

from __future__ import annotations


class ServiceError(Exception):
    """Base service exception."""


class ForbiddenAccessError(ServiceError):
    """Raised when an authenticated user lacks RBAC permissions for a resource."""


class ValidationError(ServiceError):
    """Raised when domain business rules reject input parameters."""
