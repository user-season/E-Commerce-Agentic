import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

from app.application.chat_service import ChatService
from app.core.config import Settings
from app.domain.chat import ProductCard
from openai.types.responses import ResponseFunctionToolCall


class FakeResponses:
    def __init__(self):
        self.calls = 0

    @asynccontextmanager
    async def stream(self, **kwargs):
        yield SimpleNamespace(get_final_response=self.final_response)

    async def final_response(self):
        self.calls += 1
        if self.calls == 1:
            return SimpleNamespace(id="resp-1", output=[ResponseFunctionToolCall(
                type="function_call", name="search_products", call_id="call-1",
                arguments='{"search":"phone","category_id":null,"min_price":null,'
                          '"max_price":null,"min_rating":null,"min_sold":null,'
                          '"sort":"newest","page":1,"page_size":8}',
            )], output_text="", status="completed")
        return SimpleNamespace(
            id="resp-2", output=[], output_text="Tìm thấy một sản phẩm phù hợp.", status="completed",
        )


class FakeStore:
    def __init__(self):
        self.saved = []

    def history(self, conversation_id, owner_id, limit):
        return None

    def exists(self, conversation_id):
        return False

    def create(self, conversation_id, owner_id):
        pass

    def save_turn(self, conversation_id, owner_id, message, answer):
        self.saved.append((conversation_id, owner_id, message, answer))

    def delete_empty(self, conversation_id, owner_id):
        pass


class FakeCatalog:
    async def search(self, args):
        return [ProductCard(
            id=uuid4(), name="Phone X", slug="phone-x", category_id=uuid4(), min_price=1500000,
            average_rating=4.5, review_count=2, sold_count=3, thumbnail_url=None,
            selected_variant={"price": "1500000", "available_quantity": 1},
        )]


def test_chat_service_searches_catalog_and_persists_turn():
    asyncio.run(_assert_chat_service_searches_catalog_and_persists_turn())


async def _assert_chat_service_searches_catalog_and_persists_turn():
    settings = Settings(
        OPENAI_API_KEY="test-key", JWT_SECRET="test-secret", CONVERSATION_DB_PATH=":memory:"
    )
    responses = FakeResponses()
    store = FakeStore()
    service = ChatService(
        settings=settings,
        openai=SimpleNamespace(responses=responses),
        catalog=FakeCatalog(),
        store=store,
    )

    result = await service.send(uuid4(), "Tìm điện thoại", None)

    assert result.answer == "Tìm thấy một sản phẩm phù hợp."
    assert result.products[0].name == "Phone X"
    assert store.saved[0][2:] == ("Tìm điện thoại", "Tìm thấy một sản phẩm phù hợp.")
    assert responses.calls == 2
