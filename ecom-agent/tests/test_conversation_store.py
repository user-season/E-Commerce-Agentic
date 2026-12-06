"""Check the shared in-memory double used by agent orchestration tests."""

from uuid import uuid4

from fake_conversation_store import FakeConversationStore

from app.domain.catalog import SearchProductsArgs
from app.domain.chat import ConversationState


def test_conversation_history_is_limited_and_owner_scoped():
    store = FakeConversationStore()
    conversation_id, owner_id = uuid4(), uuid4()
    store.save_turn(conversation_id, owner_id, "find a phone", "Here are options")
    store.save_turn(conversation_id, owner_id, "under 5 million", "Updated options")

    assert [item.content for item in store.history(conversation_id, owner_id, 2)] == [
        "under 5 million", "Updated options"
    ]
    assert store.history(conversation_id, uuid4(), 10) is None


def test_conversation_state_is_owner_scoped_and_saved_with_a_turn():
    store = FakeConversationStore()
    conversation_id, owner_id = uuid4(), uuid4()
    state = ConversationState(
        filters=SearchProductsArgs(search="tai nghe", max_price=2_000_000),
        result_ids=[uuid4(), uuid4()],
    )

    store.save_turn(conversation_id, owner_id, "Tai nghe dưới 2 triệu", "Có 2 mẫu.", state)

    assert store.load_state(conversation_id, owner_id) == state
    assert store.load_state(conversation_id, uuid4()) is None
    assert [item.content for item in store.history(conversation_id, owner_id, 2)] == [
        "Tai nghe dưới 2 triệu", "Có 2 mẫu.",
    ]
