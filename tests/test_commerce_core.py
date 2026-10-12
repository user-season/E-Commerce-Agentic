from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.schemas import RegisterRequest
from app.security import create_access_token, decode_access_token, hash_password, verify_password
from app.utils import json_ready, slugify


def test_slugify_supports_vietnamese_names():
    assert slugify("Đèn bàn Luma Arc") == "den-ban-luma-arc"


def test_password_hash_is_not_plaintext_and_can_be_verified():
    encoded = hash_password("StrongPass123")

    assert encoded != "StrongPass123"
    assert verify_password("StrongPass123", encoded) is True
    assert verify_password("wrong-password", encoded) is False


def test_access_token_contains_user_and_role():
    token, expires_in = create_access_token("user-public-id", "customer")
    payload = decode_access_token(token)

    assert payload["sub"] == "user-public-id"
    assert payload["role"] == "customer"
    assert expires_in > 0


def test_registration_normalizes_email():
    payload = RegisterRequest(
        email="  CUSTOMER@Example.COM ",
        password="Password123",
        full_name="Nguyen Van A",
    )

    assert payload.email == "customer@example.com"


def test_json_ready_converts_nested_values():
    from decimal import Decimal

    assert json_ready({"amount": Decimal("120000.50")}) == {"amount": 120000.5}
