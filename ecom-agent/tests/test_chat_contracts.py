import pytest
from pydantic import ValidationError

from app.domain.chat import ChatRequest, SearchProductsArgs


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
