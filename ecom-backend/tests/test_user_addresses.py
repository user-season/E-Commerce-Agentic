"""Tests for POST/GET /api/v1/users/me/addresses validation and default switching."""
from tests.test_marketplace_flow import register_and_login


def test_add_address_allows_empty_or_omitted_district_and_ward(client):
    _, headers = register_and_login(client, "addr-optional@example.com")

    empty_res = client.post(
        "/api/v1/users/me/addresses",
        headers=headers,
        json={
            "recipient_name": "Nguyen Van A",
            "recipient_phone": "0901234567",
            "province": "TP. Ho Chi Minh",
            "district": "",
            "ward": "",
            "address_line": "123 Le Loi",
            "is_default": False,
        },
    )
    assert empty_res.status_code == 201, empty_res.text
    empty_data = empty_res.json()
    assert empty_data["district"] == ""
    assert empty_data["ward"] == ""

    omitted_res = client.post(
        "/api/v1/users/me/addresses",
        headers=headers,
        json={
            "recipient_name": "  Tran Thi B  ",
            "recipient_phone": " 0912345678 ",
            "province": " Ha Noi ",
            "address_line": " 456 Kim Ma ",
        },
    )
    assert omitted_res.status_code == 201, omitted_res.text
    omitted_data = omitted_res.json()
    assert omitted_data["recipient_name"] == "Tran Thi B"
    assert omitted_data["recipient_phone"] == "0912345678"
    assert omitted_data["province"] == "Ha Noi"
    assert omitted_data["district"] == ""
    assert omitted_data["ward"] == ""
    assert omitted_data["address_line"] == "456 Kim Ma"


def test_add_address_rejects_invalid_field_lengths(client):
    _, headers = register_and_login(client, "addr-invalid@example.com")
    base = {
        "recipient_name": "Nguyen Van A",
        "recipient_phone": "0901234567",
        "province": "HCM",
        "district": "Quan 1",
        "ward": "Ben Nghe",
        "address_line": "123 Le Loi",
    }

    for overrides in (
        {"recipient_name": "A"},
        {"recipient_name": "   "},
        {"recipient_phone": "1234567"},
        {"province": "   "},
        {"address_line": "12"},
        {"district": "x" * 101},
        {"ward": "y" * 101},
    ):
        res = client.post("/api/v1/users/me/addresses", headers=headers, json={**base, **overrides})
        assert res.status_code == 422, f"Expected 422 for {overrides}, got {res.status_code}: {res.text}"


def test_add_address_switches_default_without_unique_conflict(client):
    _, headers = register_and_login(client, "addr-default@example.com")
    first = client.post(
        "/api/v1/users/me/addresses",
        headers=headers,
        json={
            "recipient_name": "First Recipient",
            "recipient_phone": "0901111111",
            "province": "HCM",
            "address_line": "111 First St",
            "is_default": True,
        },
    )
    assert first.status_code == 201, first.text

    second = client.post(
        "/api/v1/users/me/addresses",
        headers=headers,
        json={
            "recipient_name": "Second Recipient",
            "recipient_phone": "0902222222",
            "province": "HCM",
            "address_line": "222 Second St",
            "is_default": True,
        },
    )
    assert second.status_code == 201, second.text

    items = client.get("/api/v1/users/me/addresses", headers=headers).json()
    defaults = [item["id"] for item in items if item["is_default"]]
    assert defaults == [second.json()["id"]]
