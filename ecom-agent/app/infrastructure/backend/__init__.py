"""Domain-split read-only clients for the commerce backend REST API."""

from app.infrastructure.backend.catalog import PublicCatalogClient
from app.infrastructure.backend.customer import CustomerAccountClient
from app.infrastructure.backend.errors import (
    CatalogNotFound,
    CatalogRequestError,
    CatalogUnavailable,
)
from app.infrastructure.backend.seller import SellerOperationsClient

__all__ = [
    "CatalogNotFound",
    "CatalogRequestError",
    "CatalogUnavailable",
    "CustomerAccountClient",
    "PublicCatalogClient",
    "SellerOperationsClient",
]
