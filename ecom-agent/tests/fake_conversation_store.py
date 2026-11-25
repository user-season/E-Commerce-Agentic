"""In-memory conversation double for agent tests; persistence belongs to the backend."""

from datetime import UTC, datetime

from app.domain.chat import (
    ConversationDetail,
    ConversationState,
    ConversationSummary,
    StoredMessage,
)


class FakeConversationStore:
    def __init__(self):
        self.conversations = {}

    def create(self, conversation_id, owner_id, mode="customer"):
        self.conversations = {
            **self.conversations,
            conversation_id: (owner_id, mode, [], ConversationState(), datetime.now(UTC).isoformat()),
        }

    def load_context(self, conversation_id, owner_id, limit, *, mode="customer", access_token=None):
        conversation = self.conversations.get(conversation_id)
        if conversation is None or conversation[:2] != (owner_id, mode):
            return None
        return conversation[2][-limit:], conversation[3].model_copy(deep=True)

    def history(self, conversation_id, owner_id, limit, mode="customer"):
        context = self.load_context(conversation_id, owner_id, limit, mode=mode)
        return None if context is None else context[0]

    def load_state(self, conversation_id, owner_id, mode="customer"):
        context = self.load_context(conversation_id, owner_id, 1, mode=mode)
        return None if context is None else context[1]

    def save_turn(
        self, conversation_id, owner_id, user_message, answer, state=None, *,
        mode="customer", access_token=None, expect_existing=None,
    ):
        conversation = self.conversations.get(conversation_id)
        if conversation is None:
            if expect_existing:
                raise PermissionError("Conversation not found")
            conversation = (owner_id, mode, [], ConversationState(), datetime.now(UTC).isoformat())
        elif conversation[:2] != (owner_id, mode):
            raise PermissionError("Conversation not found")
        elif expect_existing is False:
            raise RuntimeError("Conversation ID collision")
        now = datetime.now(UTC).isoformat()
        messages = [
            *conversation[2],
            StoredMessage(role="user", content=user_message, created_at=now),
            StoredMessage(role="assistant", content=answer, created_at=now),
        ]
        self.conversations = {
            **self.conversations,
            conversation_id: (
                owner_id, mode, messages, (state or ConversationState()).model_copy(deep=True),
                conversation[4],
            ),
        }

    def list_conversations(self, owner_id, limit=20, mode="customer", *, access_token=None):
        return [
            ConversationSummary(
                id=conversation_id, mode=mode, title=messages[0].content.strip()[:80],
                message_count=len(messages), created_at=created_at,
                updated_at=messages[-1].created_at,
            )
            for conversation_id, (owner, stored_mode, messages, state, created_at)
            in reversed(list(self.conversations.items()))
            if owner == owner_id and stored_mode == mode and messages
        ][:limit]

    def get_conversation(
        self, conversation_id, owner_id, message_limit=100, mode="customer", *, access_token=None,
    ):
        context = self.load_context(conversation_id, owner_id, message_limit, mode=mode)
        if context is None:
            return None
        messages, state = context
        return ConversationDetail(
            id=conversation_id, mode=mode, messages=messages,
            applied_filters=state.model_filters(), created_at=self.conversations[conversation_id][4],
        )

    def delete_conversation(self, conversation_id, owner_id, mode="customer", *, access_token=None):
        if self.load_context(conversation_id, owner_id, 1, mode=mode) is None:
            return False
        self.conversations = {
            key: value for key, value in self.conversations.items() if key != conversation_id
        }
        return True
