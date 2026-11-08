"""Inboxes contain only authorized conversations with actual messages."""
from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.modules.sellers.seller_models import Shop, ShopConversation, ShopMessage
from tests.test_marketplace_flow import register_and_login


def test_empty_threads_are_hidden_until_first_message(client, db):
    owner_id, owner_headers = register_and_login(client, "history-owner@example.com")
    _, buyer_headers = register_and_login(client, "history-buyer@example.com")
    _, outsider_headers = register_and_login(client, "history-outsider@example.com")
    shop = Shop(owner_id=UUID(owner_id), name="History", slug="history")
    db.add(shop)
    db.commit()
    customer_path = "/api/v1/messages/conversations"
    seller_path = f"/api/v1/seller/shops/{shop.id}/messages/conversations"
    assert client.get(customer_path, headers=buyer_headers).json() == []
    created = client.post(f"/api/v1/shops/{shop.id}/messages/conversations", headers=buyer_headers)
    assert created.status_code == 200
    conversation_id = created.json()["id"]
    assert client.get(customer_path, headers=buyer_headers).json() == []
    assert client.get(seller_path, headers=owner_headers).json() == []

    # Receiving a message also makes this an actual conversation for the buyer.
    sent = client.post(f"/api/v1/messages/conversations/{conversation_id}/messages",
                       headers=owner_headers, json={"body": "Welcome"})
    assert sent.status_code == 201
    for path, headers in ((customer_path, buyer_headers), (seller_path, owner_headers)):
        response = client.get(path, headers=headers)
        assert response.status_code == 200
        assert [item["id"] for item in response.json()] == [conversation_id]
        assert response.json()[0]["messages"][0]["body"] == "Welcome"
    assert client.get(customer_path, headers=outsider_headers).json() == []
    assert client.get(seller_path, headers=outsider_headers).status_code == 403


def test_empty_threads_do_not_consume_customer_or_seller_inbox_pages(client, db):
    owner_id, owner_headers = register_and_login(client, "paged-history-owner@example.com")
    buyer_id, buyer_headers = register_and_login(client, "paged-history-buyer@example.com")
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    shops = [Shop(owner_id=UUID(owner_id), name=f"History {i}", slug=f"history-{i}") for i in range(45)]
    db.add_all(shops)
    db.flush()
    conversations = [ShopConversation(shop_id=shop.id, customer_id=UUID(buyer_id),
                                      updated_at=start + timedelta(seconds=i))
                     for i, shop in enumerate(shops)]
    db.add_all(conversations)
    db.flush()
    # The 22 newest threads are empty; filtering after LIMIT would hide real history.
    db.add_all([ShopMessage(conversation_id=item.id, sender_id=UUID(buyer_id), body="History")
                for item in conversations[:23]])
    # Add newer empty contacts to the seller's shop too.
    from app.modules.users.user_models import User
    contacts = [User(email=f"empty-contact-{i}@example.com", full_name="Contact", password_hash="unused")
                for i in range(22)]
    db.add_all(contacts)
    db.flush()
    db.add_all([ShopConversation(shop_id=shops[0].id, customer_id=contact.id,
                                 updated_at=start + timedelta(days=1)) for contact in contacts])
    db.commit()

    path = "/api/v1/messages/conversations"
    first = client.get(path, headers=buyer_headers).json()
    second = client.get(path, params={"offset": 20}, headers=buyer_headers).json()
    assert len(first) == 20 and len(second) == 3
    assert {item["id"] for item in first + second} == {str(item.id) for item in conversations[:23]}
    seller_inbox = client.get(f"/api/v1/seller/shops/{shops[0].id}/messages/conversations",
                              headers=owner_headers).json()
    assert [item["id"] for item in seller_inbox] == [str(conversations[0].id)]
