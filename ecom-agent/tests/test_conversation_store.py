from uuid import uuid4

from app.infrastructure.conversation_store import ConversationStore


def test_conversation_history_is_limited_and_owner_scoped(tmp_path):
    store = ConversationStore(tmp_path / "chat.sqlite3")
    conversation_id, owner_id = uuid4(), uuid4()
    store.create(conversation_id, owner_id)
    store.save_turn(conversation_id, owner_id, "find a phone", "Here are options")
    store.save_turn(conversation_id, owner_id, "under 5 million", "Updated options")

    assert [item.content for item in store.history(conversation_id, owner_id, 2)] == [
        "under 5 million", "Updated options"
    ]
    assert store.history(conversation_id, uuid4(), 10) is None
