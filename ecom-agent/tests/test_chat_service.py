import asyncio
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from openai.types.responses import ResponseFunctionToolCall

from app.application.chat_service import SEARCH_TOOL, ChatService
from app.core.config import Settings
from app.domain.chat import ConversationState, ProductCard, SearchProductsArgs

FAKE_PRODUCT_ID = UUID("00000000-0000-0000-0000-000000000001")
FAKE_PRODUCT = ProductCard(
    id=FAKE_PRODUCT_ID, name="Phone X", slug="phone-x", category_id=UUID("00000000-0000-0000-0000-000000000002"),
    min_price=1500000, average_rating=4.5, review_count=2, sold_count=3, thumbnail_url=None,
    selected_variant={"price": "1500000", "available_quantity": 1},
)
FAKE_PRODUCT_2_ID = UUID("00000000-0000-0000-0000-000000000003")
FAKE_PRODUCT_2 = FAKE_PRODUCT.model_copy(update={
    "id": FAKE_PRODUCT_2_ID, "name": "Phone Y", "slug": "phone-y",
})
FAKE_PRODUCT_NOT_SEARCHED = UUID("00000000-0000-0000-0000-000000000099")


class FakeResponses:
    def __init__(self, tool_arguments=None, selection_arguments=None):
        self.calls = 0
        self.inputs = []
        self.selection_arguments = selection_arguments
        default_tool_arguments = (
            '{"search":"phone","category_id":null,"min_price":null,'
            '"max_price":null,"min_rating":null,"min_sold":null,'
            '"brand":null,"attributes":null,"in_stock":null,'
            '"sort":"newest","page":1,"page_size":8,"clear_filters":[]}'
        )
        self.tool_arguments = [default_tool_arguments] if tool_arguments is None else tool_arguments

    @asynccontextmanager
    async def stream(self, **kwargs):
        self.inputs.append(kwargs["input"])
        yield SimpleNamespace(get_final_response=self.final_response)

    async def final_response(self):
        self.calls += 1
        if self.calls % 2:
            arguments = self.tool_arguments[(self.calls - 1) // 2]
            return SimpleNamespace(id=f"resp-{self.calls}", output=[ResponseFunctionToolCall(
                type="function_call", name="search_products", call_id=f"call-{self.calls}",
                arguments=arguments,
            )], output_text="", status="completed")
        selection = {"answer": "Tìm thấy một sản phẩm phù hợp.", "product_ids": []}
        if self.selection_arguments:
            selection.update(self.selection_arguments)
        return SimpleNamespace(
            id=f"resp-{self.calls}", output=[], output_text=json.dumps(selection), status="completed",
        )


class FakeStore:
    def __init__(self, state=None):
        self.saved = []
        self.state = state

    def history(self, conversation_id, owner_id, limit):
        return None if self.state is None else []

    def load_state(self, conversation_id, owner_id):
        return self.state

    def create(self, conversation_id, owner_id):
        pass

    def save_turn(self, conversation_id, owner_id, message, answer, state=None):
        self.saved.append((conversation_id, owner_id, message, answer, state))
        self.state = state

    def delete_empty(self, conversation_id, owner_id):
        pass


class FakeCatalog:
    def __init__(self, products=None):
        self.searches = []
        self.products = [FAKE_PRODUCT, FAKE_PRODUCT_2] if products is None else products

    async def search(self, args):
        self.searches.append(args)
        return self.products


def test_search_tool_attributes_use_strict_compatible_fixed_shape():
    properties = SEARCH_TOOL["parameters"]["properties"]
    attributes = properties["attributes"]
    item = attributes["items"]

    assert SEARCH_TOOL["strict"] is True
    assert attributes["type"] == ["array", "null"]
    assert attributes["maxItems"] == 8
    assert item["required"] == ["key", "value"]
    assert item["additionalProperties"] is False
    assert properties["clear_filters"]["items"]["enum"] == [
        "search", "category_id", "shop_id", "min_price", "max_price", "min_rating",
        "min_sold", "brand", "attributes", "in_stock",
    ]
    assert properties["clear_filters"]["description"]
    assert "shop_id" in properties
    assert "clear_filters" in SEARCH_TOOL["parameters"]["required"]
    assert "propertyNames" not in attributes
    assert "additionalProperties" not in attributes


def test_chat_service_searches_catalog_and_persists_turn():
    asyncio.run(_assert_chat_service_searches_catalog_and_persists_turn())


def test_chat_service_returns_only_model_selected_catalog_products():
    asyncio.run(_assert_chat_service_returns_only_model_selected_catalog_products())


def test_chat_service_discards_ids_not_returned_by_current_catalog_search():
    asyncio.run(_assert_chat_service_discards_unmatched_product_ids())


def test_chat_service_returns_no_cards_when_model_selects_none():
    asyncio.run(_assert_chat_service_returns_no_cards_when_model_selects_none())


def test_chat_service_converts_attribute_entries_to_catalog_mapping():
    asyncio.run(_assert_chat_service_converts_attribute_entries_to_catalog_mapping())


async def _assert_chat_service_converts_attribute_entries_to_catalog_mapping():
    settings = Settings(
        OPENAI_API_KEY="test-key", JWT_SECRET="test-secret", CONVERSATION_DB_PATH=":memory:"
    )
    tool_arguments = (
        '{"search":null,"category_id":null,"min_price":null,"max_price":null,'
        '"min_rating":null,"min_sold":null,"brand":null,'
        '"attributes":[{"key":"color","value":"đen"},{"key":"size","value":"M"}],'
        '"in_stock":null,"clear_filters":[],"sort":"newest","page":1,"page_size":8}'
    )
    responses = FakeResponses([tool_arguments])
    catalog = FakeCatalog()
    service = ChatService(
        settings=settings, openai=SimpleNamespace(responses=responses), catalog=catalog, store=FakeStore(),
    )

    await service.send(uuid4(), "Tìm áo màu đen size M", None)

    assert catalog.searches[0].attributes == {"color": "đen", "size": "M"}


def test_chat_service_rejects_invalid_attribute_entries():
    asyncio.run(_assert_chat_service_rejects_invalid_attribute_entries())


async def _assert_chat_service_rejects_invalid_attribute_entries():
    settings = Settings(
        OPENAI_API_KEY="test-key", JWT_SECRET="test-secret", CONVERSATION_DB_PATH=":memory:"
    )
    for attributes in (
        [{"key": "color", "value": "đen"}, {"key": "color", "value": "trắng"}],
        [{"key": " ", "value": "đen"}],
        [{"key": "color", "value": "x" * 81}],
        [{"key": f"x{index}", "value": "blue"} for index in range(9)],
    ):
        response_args = {
            "search": None, "category_id": None, "min_price": None, "max_price": None,
            "min_rating": None, "min_sold": None, "brand": None,
            "attributes": attributes, "in_stock": None, "sort": "newest", "page": 1,
            "page_size": 8,
        }
        responses = FakeResponses([json.dumps(response_args)])
        catalog = FakeCatalog()
        service = ChatService(
            settings=settings, openai=SimpleNamespace(responses=responses),
            catalog=catalog, store=FakeStore(),
        )
        await service.send(uuid4(), "Tìm sản phẩm", None)

        assert catalog.searches == []
        tool_output = json.loads(responses.inputs[1][-1]["output"])
        assert tool_output["error"] == "invalid_arguments"


async def _assert_chat_service_searches_catalog_and_persists_turn():
    settings = Settings(
        OPENAI_API_KEY="test-key", JWT_SECRET="test-secret", CONVERSATION_DB_PATH=":memory:"
    )
    responses = FakeResponses(selection_arguments={
        "answer": "Phone X là lựa chọn phù hợp.", "product_ids": [str(FAKE_PRODUCT_ID)],
    })
    store = FakeStore()
    catalog = FakeCatalog()
    service = ChatService(
        settings=settings,
        openai=SimpleNamespace(responses=responses),
        catalog=catalog,
        store=store,
    )

    result = await service.send(uuid4(), "Tìm điện thoại", None)

    assert result.answer == "Phone X là lựa chọn phù hợp."
    assert result.products == [FAKE_PRODUCT]
    assert store.saved[0][2:4] == ("Tìm điện thoại", "Phone X là lựa chọn phù hợp.")
    assert store.saved[0][4].filters.search == "phone"
    assert store.saved[0][4].result_ids == [FAKE_PRODUCT_ID, FAKE_PRODUCT_2_ID]
    assert responses.calls == 2


async def _assert_chat_service_returns_only_model_selected_catalog_products():
    settings = Settings(
        OPENAI_API_KEY="test-key", JWT_SECRET="test-secret", CONVERSATION_DB_PATH=":memory:"
    )
    responses = FakeResponses(selection_arguments={
        "answer": "Phone Y phù hợp.", "product_ids": [str(FAKE_PRODUCT_2.id)],
    })
    service = ChatService(
        settings=settings, openai=SimpleNamespace(responses=responses),
        catalog=FakeCatalog(), store=FakeStore(),
    )

    result = await service.send(uuid4(), "Tìm một điện thoại", None)

    assert result.answer == "Phone Y phù hợp."
    assert result.products == [FAKE_PRODUCT_2]


async def _assert_chat_service_discards_unmatched_product_ids():
    settings = Settings(
        OPENAI_API_KEY="test-key", JWT_SECRET="test-secret", CONVERSATION_DB_PATH=":memory:"
    )
    responses = FakeResponses(selection_arguments={
        "product_ids": [str(FAKE_PRODUCT_ID), str(FAKE_PRODUCT_NOT_SEARCHED)],
    })
    service = ChatService(
        settings=settings, openai=SimpleNamespace(responses=responses),
        catalog=FakeCatalog(), store=FakeStore(),
    )

    result = await service.send(uuid4(), "Tìm điện thoại", None)

    assert result.products == [FAKE_PRODUCT]


async def _assert_chat_service_returns_no_cards_when_model_selects_none():
    settings = Settings(
        OPENAI_API_KEY="test-key", JWT_SECRET="test-secret", CONVERSATION_DB_PATH=":memory:"
    )
    responses = FakeResponses(selection_arguments={"product_ids": []})
    service = ChatService(
        settings=settings, openai=SimpleNamespace(responses=responses),
        catalog=FakeCatalog(), store=FakeStore(),
    )

    result = await service.send(uuid4(), "Tìm điện thoại", None)

    assert result.products == []


def test_chat_service_retains_filters_when_refining_search():
    asyncio.run(_assert_chat_service_retains_filters())


def test_chat_service_clears_only_requested_filter():
    asyncio.run(_assert_chat_service_filter_update(
        initial=SearchProductsArgs(search="laptop", brand="Sony", max_price=1000),
        arguments={"clear_filters": ["brand"], "page": 1},
        expected={"search": "laptop", "brand": None, "max_price": 1000, "page": 1},
    ))


def test_chat_service_reset_clears_criteria_and_preserves_sort_and_page_size():
    asyncio.run(_assert_chat_service_filter_update(
        initial=SearchProductsArgs(
            search="laptop", category_id=uuid4(), min_price=100, max_price=1000,
            min_rating=4, min_sold=5, brand="Sony", attributes={"color": "black"},
            in_stock=True, sort="price_desc", page=3, page_size=5,
        ),
        arguments={
            "clear_filters": [
                "search", "category_id", "min_price", "max_price", "min_rating",
                "min_sold", "brand", "attributes", "in_stock",
            ],
            "sort": None, "page": 1,
        },
        expected={
            "search": None, "category_id": None, "min_price": None, "max_price": None,
            "min_rating": None, "min_sold": None, "brand": None, "attributes": None,
            "in_stock": None, "sort": "price_desc", "page": 1, "page_size": 5,
        },
    ))


def test_chat_service_normalizes_overlapping_clear_filters_with_new_value():
    shop_id = uuid4()
    asyncio.run(_assert_chat_service_filter_update(
        initial=SearchProductsArgs(search="Samsung", brand="Samsung", max_price=20_000_000),
        arguments={
            "search": "iPhone",
            "shop_id": str(shop_id),
            "clear_filters": ["search", "brand"],
            "page": 1,
        },
        expected={
            "search": "iPhone",
            "shop_id": shop_id,
            "brand": None,
            "max_price": 20_000_000,
            "page": 1,
        },
    ))


def test_chat_service_recovers_from_invalid_tool_arguments():
    asyncio.run(_assert_chat_service_recovers_from_invalid_tool_arguments())


async def _assert_chat_service_recovers_from_invalid_tool_arguments():
    settings = Settings(
        OPENAI_API_KEY="test-key", JWT_SECRET="test-secret", CONVERSATION_DB_PATH=":memory:"
    )
    valid_args = json.dumps({
        "search": "iPhone", "shop_id": None, "category_id": None, "min_price": None,
        "max_price": None, "min_rating": None, "min_sold": None, "brand": None,
        "attributes": None, "in_stock": None, "sort": "newest", "page": 1,
        "page_size": 8, "clear_filters": ["max_price"],
    })
    invalid_cases = (
        json.dumps({
            "search": None, "category_id": None, "min_price": None, "max_price": None,
            "min_rating": None, "min_sold": None, "brand": None, "attributes": None,
            "in_stock": None, "sort": "newest", "page": 1, "page_size": 8,
            "clear_filters": ["sort"],
        }),
        json.dumps({
            "search": None, "category_id": None, "min_price": 200, "max_price": None,
            "min_rating": None, "min_sold": None, "brand": None, "attributes": None,
            "in_stock": None, "sort": "newest", "page": 1, "page_size": 8,
            "clear_filters": [],
        }),
        "{not-valid-json",
    )

    class RecoveryResponses:
        def __init__(self, first_arguments: str):
            self.calls = 0
            self.inputs = []
            self.first_arguments = first_arguments

        @asynccontextmanager
        async def stream(self, **kwargs):
            self.inputs.append(kwargs["input"])
            yield SimpleNamespace(get_final_response=self.final_response)

        async def final_response(self):
            self.calls += 1
            if self.calls == 1:
                return SimpleNamespace(id="resp-1", output=[ResponseFunctionToolCall(
                    type="function_call", name="search_products", call_id="call-1",
                    arguments=self.first_arguments,
                )], output_text="", status="completed")
            if self.calls == 2:
                return SimpleNamespace(id="resp-2", output=[ResponseFunctionToolCall(
                    type="function_call", name="search_products", call_id="call-2",
                    arguments=valid_args,
                )], output_text="", status="completed")
            return SimpleNamespace(
                id="resp-3", output=[],
                output_text=json.dumps({"answer": "Đã tìm thấy iPhone.", "product_ids": [str(FAKE_PRODUCT_ID)]}),
                status="completed",
            )

    for bad_arguments in invalid_cases:
        conversation_id, owner_id = uuid4(), uuid4()
        initial_state = ConversationState(filters=SearchProductsArgs(max_price=100))
        responses = RecoveryResponses(bad_arguments)
        catalog = FakeCatalog()
        store = FakeStore(state=initial_state)
        service = ChatService(
            settings=settings,
            openai=SimpleNamespace(responses=responses),
            catalog=catalog,
            store=store,
        )

        result = await service.send(owner_id, "Tìm iPhone", conversation_id)

        first_tool_output = json.loads(responses.inputs[1][-1]["output"])
        assert first_tool_output["error"] == "invalid_arguments"
        assert len(catalog.searches) == 1
        assert catalog.searches[0].search == "iPhone"
        assert catalog.searches[0].max_price is None
        assert result.answer == "Đã tìm thấy iPhone."
        assert result.products == [FAKE_PRODUCT]


async def _assert_chat_service_filter_update(initial, arguments, expected):
    settings = Settings(
        OPENAI_API_KEY="test-key", JWT_SECRET="test-secret", CONVERSATION_DB_PATH=":memory:"
    )
    tool_arguments = {
        "search": None, "category_id": None, "min_price": None, "max_price": None,
        "min_rating": None, "min_sold": None, "brand": None, "attributes": None,
        "in_stock": None, "sort": "newest", "page": initial.page,
        "page_size": initial.page_size, "clear_filters": [], **arguments,
    }
    conversation_id, owner_id = uuid4(), uuid4()
    store = FakeStore(state=ConversationState(filters=initial))
    catalog = FakeCatalog()
    service = ChatService(
        settings=settings,
        openai=SimpleNamespace(responses=FakeResponses([json.dumps(tool_arguments)])),
        catalog=catalog,
        store=store,
    )

    await service.send(owner_id, "Update filters", conversation_id)

    final_filters = store.saved[0][4].filters.model_dump()
    assert catalog.searches[0].model_dump() == final_filters
    for field, value in expected.items():
        assert final_filters[field] == value


async def _assert_chat_service_retains_filters():
    settings = Settings(
        OPENAI_API_KEY="test-key", JWT_SECRET="test-secret", CONVERSATION_DB_PATH=":memory:"
    )
    conversation_id, owner_id = uuid4(), uuid4()
    tool_arguments = (
        '{"search":null,"category_id":null,"min_price":null,"max_price":25000000,'
        '"min_rating":null,"min_sold":null,"brand":"Sony","attributes":null,'
        '"in_stock":null,"clear_filters":[],"sort":"price_desc","page":3,"page_size":5}'
    )
    responses = FakeResponses(
        [tool_arguments], selection_arguments={"product_ids": [str(FAKE_PRODUCT_ID)]},
    )
    state = ConversationState(filters=SearchProductsArgs(
        search="laptop", max_price=20000000, sort="price_desc", page=3, page_size=5,
    ))
    store = FakeStore(state=state)
    catalog = FakeCatalog()
    service = ChatService(
        settings=settings, openai=SimpleNamespace(responses=responses), catalog=catalog, store=store,
    )

    await service.send(owner_id, "Tăng ngân sách lên 25 triệu và ưu tiên Sony", conversation_id)

    assert catalog.searches[0].search == "laptop"
    assert catalog.searches[0].max_price == 25000000
    assert catalog.searches[0].brand == "Sony"
    assert catalog.searches[0].sort == "price_desc"
    assert catalog.searches[0].page == 3
    assert catalog.searches[0].page_size == 5
    assert store.saved[0][4].filters.search == "laptop"
    assert store.saved[0][4].filters.max_price == 25000000
    assert store.saved[0][4].filters.brand == "Sony"
    assert store.saved[0][4].result_ids == [FAKE_PRODUCT_ID, FAKE_PRODUCT_2_ID]
