"""Admin detail contracts: pending content, explicit fields and access control."""
from uuid import UUID, uuid4

import pytest

from app.modules.access.models import Role, UserRole
from app.modules.catalog.models import Brand, Category, Product, ProductImage, ProductVariant
from app.modules.sellers.seller_models import SellerApplication, Shop
from app.modules.users.user_models import Address, User
from tests.test_marketplace_flow import register_and_login


def make_admin(db, user_id):
    role = Role(code="ADMIN", name="Admin")
    db.add(role)
    db.flush()
    db.add(UserRole(user_id=UUID(user_id), role_id=role.id))
    db.commit()


@pytest.fixture
def detail_records(client, db):
    admin_id, admin_headers = register_and_login(client, "detail-admin@example.com")
    seller_id, seller_headers = register_and_login(client, "detail-seller@example.com")
    make_admin(db, admin_id)
    seller = db.get(User, UUID(seller_id))
    seller.phone = "0901234567"
    shop = Shop(owner_id=seller.id, name="Pending Shop", slug="pending-shop", description="Shop description", status="suspended")
    category = Category(name="Category", slug="category")
    brand = Brand(name="Brand", slug="brand")
    db.add_all([shop, category, brand])
    db.flush()
    product = Product(shop_id=shop.id, category_id=category.id, brand_id=brand.id,
                      name="Pending Product", slug="pending-product", description="Detailed product", status="pending")
    application = SellerApplication(applicant_id=seller.id, shop_name="Requested Shop",
                                    slug="requested-shop", business_type="company", status="pending")
    address = Address(user_id=seller.id, recipient_name="Recipient", recipient_phone="0901111222",
                      province="HCM", district="District", ward="Ward", address_line="123 Test Street", is_default=True)
    db.add_all([product, application, address])
    db.flush()
    variant = ProductVariant(product_id=product.id, sku="PENDING-SKU", price="123.45",
                             attributes={"color": "navy"}, is_active=False)
    db.add(variant)
    db.flush()
    db.add(ProductImage(product_id=product.id, variant_id=variant.id, url="https://example.com/detail.jpg", sort_order=1))
    db.commit()
    return {"admin": admin_headers, "seller": seller_headers, "users": seller.id,
            "shops": shop.id, "products": product.id, "seller-applications": application.id}


@pytest.mark.parametrize("resource", ["users", "shops", "products", "seller-applications"])
def test_admin_detail_requires_admin_and_handles_missing_record(client, detail_records, resource):
    path = f"/api/v1/admin/{resource}/{detail_records[resource]}"
    assert client.get(path).status_code == 401
    assert client.get(path, headers=detail_records["seller"]).status_code == 403
    assert client.get(path, headers=detail_records["admin"]).status_code == 200
    assert client.get(f"/api/v1/admin/{resource}/{uuid4()}", headers=detail_records["admin"]).status_code == 404
    assert client.get(f"/api/v1/admin/{resource}/invalid", headers=detail_records["admin"]).status_code == 422


def test_admin_user_profile_addresses_roles_and_safe_fields(client, detail_records):
    response = client.get(f"/api/v1/admin/users/{detail_records['users']}", headers=detail_records["admin"])
    payload = response.json()
    assert payload["phone"] == "0901234567"
    assert isinstance(payload["roles"], list)
    assert payload["addresses"][0]["address_line"] == "123 Test Street"
    assert payload["addresses"][0]["recipient_phone"] == "0901111222"
    assert payload["counts"] == {"orders": 0, "shops": 1}
    assert set(payload) == {"id", "email", "full_name", "phone", "status", "roles", "created_at", "addresses", "counts"}
    assert "user_id" not in payload["addresses"][0]


def test_admin_can_inspect_pending_product_variants_images_and_inactive_shop(client, detail_records):
    assert client.get(f"/api/v1/products/{detail_records['products']}").status_code == 404
    assert client.get(f"/api/v1/shops/{detail_records['shops']}").status_code == 404
    payload = client.get(f"/api/v1/admin/products/{detail_records['products']}", headers=detail_records["admin"]).json()
    assert payload["status"] == "pending" and payload["description"] == "Detailed product"
    assert payload["shop_name"] == "Pending Shop"
    assert payload["category_name"] == "Category" and payload["brand_name"] == "Brand"
    assert payload["variants"][0]["sku"] == "PENDING-SKU"
    assert payload["variants"][0]["price"] == "123.45"
    assert payload["variants"][0]["is_active"] is False
    assert payload["images"][0]["url"] == "https://example.com/detail.jpg"
    shop = client.get(f"/api/v1/admin/shops/{detail_records['shops']}", headers=detail_records["admin"]).json()
    assert shop["owner_id"] == str(detail_records["users"])
    assert shop["owner"]["phone"] == "0901234567"
    assert shop["counts"] == {"products": 1, "orders": 0}
    assert set(shop["owner"]) == {"id", "email", "full_name", "phone", "status"}


def test_admin_can_inspect_seller_application_before_decision(client, detail_records):
    payload = client.get(f"/api/v1/admin/seller-applications/{detail_records['seller-applications']}", headers=detail_records["admin"]).json()
    assert payload["business_type"] == "company"
    assert payload["shop_name"] == "Requested Shop"
    assert payload["status"] == "pending" and payload["reviewed_at"] is None
    assert payload["applicant"]["email"] == "detail-seller@example.com"
    assert set(payload["applicant"]) == {"id", "email", "full_name", "phone", "status"}
