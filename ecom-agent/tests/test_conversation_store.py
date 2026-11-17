from uuid import UUID, uuid4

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


def test_conversation_state_is_owner_scoped_and_saved_with_a_turn(tmp_path):
    from app.domain.chat import ConversationState, SearchProductsArgs

    store = ConversationStore(tmp_path / "chat.sqlite3")
    conversation_id, owner_id = uuid4(), uuid4()
    state = ConversationState(
        filters=SearchProductsArgs(search="tai nghe", max_price=2_000_000),
        result_ids=[uuid4(), uuid4()],
    )
    store.create(conversation_id, owner_id)

    store.save_turn(conversation_id, owner_id, "Tai nghe dưới 2 triệu", "Có 2 mẫu.", state)

    assert store.load_state(conversation_id, owner_id) == state
    assert store.load_state(conversation_id, uuid4()) is None
    assert [item.content for item in store.history(conversation_id, owner_id, 2)] == [
        "Tai nghe dưới 2 triệu", "Có 2 mẫu.",
    ]


def test_legacy_conversation_database_gets_empty_state_on_migration(tmp_path):
    import sqlite3

    path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE conversations (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, "
            "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        connection.execute(
            "CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "conversation_id TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL, "
            "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        conversation_id, owner_id = str(uuid4()), str(uuid4())
        connection.execute(
            "INSERT INTO conversations(id, owner_id) VALUES (?, ?)",
            (conversation_id, owner_id),
        )

    store = ConversationStore(path)

    assert store.load_state(UUID(conversation_id), UUID(owner_id)) is not None
    assert store.load_state(UUID(conversation_id), UUID(owner_id)).result_ids == []
    assert store.history(UUID(conversation_id), UUID(owner_id), 10) == []
