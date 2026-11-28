from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.domain.catalog import SearchProductsArgs
from app.domain.chat import ChatRequest, ConversationState
from app.domain.customer import CartSummary, MyOrdersArgs
from app.domain.seller import SellerAnalyticsArgs


def test_catalog_models_preserve_filter_validation_and_backend_serialization():
    args = SearchProductsArgs(min_price=Decimal("10"), max_price=Decimal("20"))

    assert args.backend_params()["min_price"] == "10"
    assert args.backend_params()["max_price"] == "20"
    with pytest.raises(ValidationError):
        SearchProductsArgs(min_price=20, max_price=10)


def test_customer_models_preserve_defaults_and_decimal_types():
    assert MyOrdersArgs().page_size == 10
    assert CartSummary().total == Decimal(0)


def test_seller_models_preserve_strict_numeric_bounds():
    with pytest.raises(ValidationError):
        SellerAnalyticsArgs(shop_id=uuid4(), days=0, low_stock_threshold=5)


def test_chat_models_keep_customer_default_and_state_serialization():
    request = ChatRequest(message="  hello  ")
    state = ConversationState()

    assert request.message == "hello"
    assert request.mode == "customer"
    assert state.model_dump(mode="json")["filters"]["sort"] == "newest"
