import json
import sqlite3
from pathlib import Path
from uuid import UUID

from pydantic import ValidationError

from app.domain.chat import (
    ConversationDetail,
    ConversationState,
    ConversationSummary,
    StoredMessage,
)


class ConversationStore:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            if str(self.path) != ":memory:":
                connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL REFERENCES conversations(id),
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(conversations)")}
            if "state" not in columns:
                connection.execute("ALTER TABLE conversations ADD COLUMN state TEXT NOT NULL DEFAULT '{}' ")
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_messages_conversation ON messages(conversation_id, id)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_conversations_owner ON conversations(owner_id, created_at)"
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def history(
        self, conversation_id: UUID, owner_id: UUID, limit: int
    ) -> list[StoredMessage] | None:
        with self._connect() as connection:
            conversation = connection.execute(
                "SELECT id FROM conversations WHERE id = ? AND owner_id = ?",
                (str(conversation_id), str(owner_id)),
            ).fetchone()
            if conversation is None:
                return None
            rows = connection.execute(
                "SELECT role, content, created_at FROM messages "
                "WHERE conversation_id = ? ORDER BY id DESC LIMIT ?",
                (str(conversation_id), limit),
            ).fetchall()
        return [
            StoredMessage(role=row["role"], content=row["content"], created_at=row["created_at"])
            for row in reversed(rows)
        ]

    def create(self, conversation_id: UUID, owner_id: UUID) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO conversations(id, owner_id) VALUES (?, ?)",
                (str(conversation_id), str(owner_id)),
            )

    def delete_empty(self, conversation_id: UUID, owner_id: UUID) -> None:
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM conversations WHERE id = ? AND owner_id = ? "
                "AND NOT EXISTS (SELECT 1 FROM messages WHERE conversation_id = ?)",
                (str(conversation_id), str(owner_id), str(conversation_id)),
            )

    def load_state(self, conversation_id: UUID, owner_id: UUID) -> ConversationState | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT state FROM conversations WHERE id = ? AND owner_id = ?",
                (str(conversation_id), str(owner_id)),
            ).fetchone()
        if row is None:
            return None
        try:
            return ConversationState.model_validate_json(row["state"])
        except (ValidationError, ValueError, TypeError):
            return ConversationState()

    def save_turn(
        self, conversation_id: UUID, owner_id: UUID, user_message: str, answer: str,
        state: ConversationState | None = None,
    ) -> None:
        state_json = json.dumps((state or ConversationState()).model_dump(mode="json"))
        with self._connect() as connection:
            owner = connection.execute(
                "SELECT 1 FROM conversations WHERE id = ? AND owner_id = ?",
                (str(conversation_id), str(owner_id)),
            ).fetchone()
            if owner is None:
                raise PermissionError("Conversation not found")
            connection.executemany(
                "INSERT INTO messages(conversation_id, role, content) VALUES (?, ?, ?)",
                [(str(conversation_id), "user", user_message), (str(conversation_id), "assistant", answer)],
            )
            connection.execute(
                "UPDATE conversations SET state = ? WHERE id = ? AND owner_id = ?",
                (state_json, str(conversation_id), str(owner_id)),
            )

    def list_conversations(self, owner_id: UUID, limit: int = 20) -> list[ConversationSummary]:
        bounded_limit = max(1, min(limit, 100))
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    c.id,
                    c.created_at,
                    COUNT(m.id) AS message_count,
                    COALESCE(MAX(m.created_at), c.created_at) AS updated_at,
                    COALESCE(
                        (
                            SELECT m2.content
                            FROM messages m2
                            WHERE m2.conversation_id = c.id AND m2.role = 'user'
                            ORDER BY m2.id ASC
                            LIMIT 1
                        ),
                        'Cuộc trò chuyện mới'
                    ) AS first_user_message
                FROM conversations c
                LEFT JOIN messages m ON m.conversation_id = c.id
                WHERE c.owner_id = ?
                GROUP BY c.id
                HAVING COUNT(m.id) > 0
                ORDER BY COALESCE(MAX(m.id), 0) DESC, c.created_at DESC
                LIMIT ?
                """,
                (str(owner_id), bounded_limit),
            ).fetchall()
        return [
            ConversationSummary(
                id=UUID(row["id"]),
                title=str(row["first_user_message"]).strip()[:80] or "Cuộc trò chuyện mới",
                message_count=int(row["message_count"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
            for row in rows
        ]

    def get_conversation(
        self, conversation_id: UUID, owner_id: UUID, message_limit: int = 100,
    ) -> ConversationDetail | None:
        bounded_limit = max(1, min(message_limit, 200))
        with self._connect() as connection:
            conv = connection.execute(
                "SELECT id, state, created_at FROM conversations WHERE id = ? AND owner_id = ?",
                (str(conversation_id), str(owner_id)),
            ).fetchone()
            if conv is None:
                return None
            rows = connection.execute(
                "SELECT role, content, created_at FROM messages "
                "WHERE conversation_id = ? ORDER BY id DESC LIMIT ?",
                (str(conversation_id), bounded_limit),
            ).fetchall()
        try:
            state = ConversationState.model_validate_json(conv["state"])
        except (ValidationError, ValueError, TypeError):
            state = ConversationState()
        return ConversationDetail(
            id=UUID(conv["id"]),
            messages=[
                StoredMessage(role=row["role"], content=row["content"], created_at=row["created_at"])
                for row in reversed(rows)
            ],
            applied_filters=state.model_filters(),
            created_at=conv["created_at"],
        )

    def delete_conversation(self, conversation_id: UUID, owner_id: UUID) -> bool:
        with self._connect() as connection:
            owner = connection.execute(
                "SELECT 1 FROM conversations WHERE id = ? AND owner_id = ?",
                (str(conversation_id), str(owner_id)),
            ).fetchone()
            if owner is None:
                return False
            connection.execute(
                "DELETE FROM messages WHERE conversation_id = ?",
                (str(conversation_id),),
            )
            connection.execute(
                "DELETE FROM conversations WHERE id = ? AND owner_id = ?",
                (str(conversation_id), str(owner_id)),
            )
            return True
