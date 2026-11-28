"""Shared backend exceptions for catalog, customer, and seller HTTP clients."""


class CatalogUnavailable(RuntimeError):
    """Raised when the commerce backend is unreachable or returns a server error."""


class CatalogNotFound(RuntimeError):
    """Raised when a requested commerce resource does not exist (HTTP 404)."""


class CatalogRequestError(RuntimeError):
    """Raised when the commerce backend rejects a client request (HTTP 4xx)."""
