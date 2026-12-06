"""Construct the explicit quote/consent contract for API integration scenarios."""
from uuid import uuid4


def checkout_request(client, *, headers, json):
    payload = {"payment_method": "COD", **json}
    if "cart_item_ids" not in payload:
        cart = client.get("/api/v1/cart", headers=headers)
        payload["cart_item_ids"] = [item["id"] for item in cart.json()["items"]]
    quote = client.post("/api/v1/checkout/quote", headers=headers, json=payload)
    # Invalid ownership / unavailable lines still go through the commit endpoint.
    data = quote.json() if quote.status_code == 200 else {}
    payload.update(expected_total=data.get("total_amount", "0.00"),
                   quote_token=data.get("quote_token", "0" * 64), idempotency_key=str(uuid4()))
    return client.post("/api/v1/checkout", headers=headers, json=payload)
