"""Exercise the real revision against a populated DB, not metadata.create_all()."""
from uuid import UUID

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.modules.sellers.seller_models import ShopConversation, ShopMessage
from scripts.migrate_shop_messaging import migrate_shop_messaging


@pytest.fixture
def legacy_connection():
    engine = create_engine('sqlite+pysqlite://')
    with engine.begin() as connection:
        connection.execute(text('PRAGMA foreign_keys=ON'))
        connection.execute(text('CREATE TABLE users (id CHAR(32) PRIMARY KEY, email TEXT)'))
        connection.execute(text('CREATE TABLE shops (id CHAR(32) PRIMARY KEY, owner_id CHAR(32) REFERENCES users(id))'))
        connection.execute(text("INSERT INTO users VALUES ('11111111111111111111111111111111', 'legacy@example.com')"))
        connection.execute(text("INSERT INTO shops VALUES ('22222222222222222222222222222222', '11111111111111111111111111111111')"))
        yield connection
    engine.dispose()


def test_bootstrap_messaging_upgrade_preserves_data_and_supports_orm_writes(legacy_connection):
    connection = legacy_connection
    assert migrate_shop_messaging(connection) is True
    inspector = inspect(connection)
    assert inspector.has_table('shop_conversations') and inspector.has_table('shop_messages')
    assert not inspector.has_table('alembic_version')
    assert connection.scalar(text('SELECT email FROM users')) == 'legacy@example.com'
    assert len(inspector.get_indexes('shop_conversations')) == 2
    assert len(inspector.get_indexes('shop_messages')) == 2
    assert inspector.get_unique_constraints('shop_conversations')[0]['column_names'] == ['shop_id', 'customer_id']
    with Session(bind=connection) as session:
        conversation = ShopConversation(shop_id=UUID('22222222-2222-2222-2222-222222222222'),
                                        customer_id=UUID('11111111-1111-1111-1111-111111111111'))
        session.add(conversation)
        session.flush()
        message = ShopMessage(conversation_id=conversation.id, sender_id=conversation.customer_id, body='Persistent message')
        session.add(message)
        session.flush()
        assert session.get(ShopMessage, message.id).body == 'Persistent message'
        assert migrate_shop_messaging(connection) is False
        assert connection.scalar(text('SELECT count(*) FROM shop_messages')) == 1
    assert connection.execute(text('PRAGMA foreign_key_check')).all() == []


def test_repair_refuses_alembic_managed_database(legacy_connection):
    legacy_connection.execute(text('CREATE TABLE alembic_version (version_num VARCHAR(32))'))
    with pytest.raises(RuntimeError, match='Alembic tracking'):
        migrate_shop_messaging(legacy_connection)
    assert not inspect(legacy_connection).has_table('shop_conversations')


def test_repair_refuses_partial_messaging_schema(legacy_connection):
    legacy_connection.execute(text('CREATE TABLE shop_conversations (id CHAR(32) PRIMARY KEY)'))
    with pytest.raises(RuntimeError, match='partially present'):
        migrate_shop_messaging(legacy_connection)
    assert not inspect(legacy_connection).has_table('shop_messages')
