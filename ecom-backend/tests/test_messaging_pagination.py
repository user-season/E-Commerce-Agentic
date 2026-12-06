"""Bounded inbox/history contract and authorization regression tests."""
from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.modules.sellers.seller_models import Shop, ShopConversation, ShopMessage
from tests.test_marketplace_flow import register_and_login


def test_bounded_history_cursor_and_access(client, db):
    owner_id, owner_headers = register_and_login(client, "message-owner@example.com")
    buyer_id, buyer_headers = register_and_login(client, "message-buyer@example.com")
    _, outsider_headers = register_and_login(client, "message-outsider@example.com")
    shop = Shop(owner_id=UUID(owner_id), name="Messages", slug="messages")
    db.add(shop)
    db.flush()
    conversation = ShopConversation(shop_id=shop.id, customer_id=UUID(buyer_id))
    db.add(conversation)
    db.flush()
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    db.add_all([ShopMessage(conversation_id=conversation.id, sender_id=UUID(buyer_id),
                           body=str(index), created_at=start + timedelta(seconds=index)) for index in range(125)])
    db.commit()
    inbox = client.get("/api/v1/messages/conversations", headers=buyer_headers).json()
    assert len(inbox) == 1
    assert [item["body"] for item in inbox[0]["messages"]] == [str(i) for i in range(75, 125)]
    path = f"/api/v1/messages/conversations/{conversation.id}/messages"
    first = client.get(path, headers=owner_headers).json()
    assert first == inbox[0]["messages"]
    second = client.get(path, params={"before": first[0]["id"]}, headers=buyer_headers).json()
    third = client.get(path, params={"before": second[0]["id"]}, headers=buyer_headers).json()
    assert [item["body"] for item in third + second + first] == [str(i) for i in range(125)]
    assert client.get(path, headers=outsider_headers).status_code == 403
    assert client.get(path, params={"limit": 51}, headers=buyer_headers).status_code == 422
    assert client.get(path, params={"before": str(shop.id)}, headers=buyer_headers).status_code == 404
    response = client.post(path, json={"body": "Committed"}, headers=owner_headers)
    assert response.status_code == 201
    assert response.json()["body"] == "Committed"


def test_seller_inbox_pages_conversations(client, db):
    owner_id, headers = register_and_login(client, "inbox-owner@example.com")
    shop = Shop(owner_id=UUID(owner_id), name="Inbox", slug="inbox")
    db.add(shop)
    db.flush()
    for index in range(23):
        buyer_id, _ = register_and_login(client, f"inbox-buyer-{index}@example.com")
        conversation = ShopConversation(shop_id=shop.id, customer_id=UUID(buyer_id))
        db.add(conversation)
        db.flush()
        db.add(ShopMessage(conversation_id=conversation.id, sender_id=UUID(buyer_id), body="Hello"))
    db.commit()
    path = f"/api/v1/seller/shops/{shop.id}/messages/conversations"
    first = client.get(path, headers=headers).json()
    second = client.get(path, params={"offset": 20}, headers=headers).json()
    assert len(first) == 20 and len(second) == 3
    assert len({item["id"] for item in first + second}) == 23
    assert client.get(path, params={"limit": 21}, headers=headers).status_code == 422
