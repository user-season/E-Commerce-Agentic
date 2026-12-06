from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.domain.catalog import SearchProductsArgs
from app.domain.chat import ChatRequest, ConversationState


def test_chat_request_requires_nonblank_message():
    with pytest.raises(ValidationError):
        ChatRequest(message="  ")


def test_search_arguments_bound_page_size_and_validate_price_range():
    with pytest.raises(ValidationError):
        SearchProductsArgs(search="phone", page_size=101)
    with pytest.raises(ValidationError):
        SearchProductsArgs(min_price=500, max_price=100)


def test_search_arguments_defaults_are_bounded():
    args = SearchProductsArgs(search="phone")
    assert args.page == 1
    assert args.page_size == 8


def test_search_arguments_accept_exact_brand_variant_and_stock_filters():
    args = SearchProductsArgs(
        search="tai nghe", brand="Sony", attributes={"color": "đen"}, in_stock=True,
    )

    assert args.backend_params() == {
        "search": "tai nghe", "brand": "Sony", "attributes": {"color": "đen"},
        "in_stock": True, "sort": "newest", "page": 1, "page_size": 8,
    }


def test_search_arguments_reject_unbounded_attribute_values():
    with pytest.raises(ValidationError):
        SearchProductsArgs(attributes={"x" * 41: "blue"})
    with pytest.raises(ValidationError):
        SearchProductsArgs(attributes={"color": "x" * 81})


def test_conversation_state_bounds_result_ids_and_filters():
    state = ConversationState(
        filters=SearchProductsArgs(search="tai nghe", max_price=2_000_000),
        result_ids=[uuid4(), uuid4()],
        pending_clarification="Bạn muốn màu nào?",
    )

    assert state.filters.max_price == 2_000_000
    assert len(state.result_ids) == 2
    assert state.pending_clarification == "Bạn muốn màu nào?"
    with pytest.raises(ValidationError):
        ConversationState(result_ids=[uuid4() for _ in range(21)])


def test_conversation_state_updates_and_clears_filters_immutably():
    state = ConversationState(filters=SearchProductsArgs(
        search="laptop", min_price=10, max_price=100, brand="Sony", sort="price_desc", page=3,
    ))

    updated = state.merge_filters({"max_price": 200}, {"brand"})

    assert updated.filters.search == "laptop"
    assert updated.filters.min_price == 10
    assert updated.filters.max_price == 200
    assert updated.filters.brand is None
    assert updated.filters.sort == "price_desc"
    assert updated.filters.page == 3
    assert state.filters.max_price == 100
    assert state.filters.brand == "Sony"


def test_conversation_state_filter_update_validates_merged_values():
    state = ConversationState(filters=SearchProductsArgs(min_price=50, max_price=100))

    with pytest.raises(ValidationError):
        state.merge_filters({"min_price": 200}, set())

    with pytest.raises(ValueError):
        state.merge_filters({"unknown_filter": "value"}, set())

    with pytest.raises(ValueError):
        state.merge_filters({"max_price": 75}, {"max_price"})

    assert state.filters.min_price == 50
    assert state.filters.max_price == 100
