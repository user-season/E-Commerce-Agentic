"""Import all ORM models here for Alembic metadata discovery."""
from app.modules.access.models import Permission, Role, RolePermission, UserRole
from app.modules.auth.auth_models import AuthAccount, RefreshSession
from app.modules.users.user_models import Address, User, Wishlist, FollowedShop
# from app.modules.auth.models import AuthAccount
from app.modules.sellers.seller_models import Shop, ShopMember, SellerApplication, ShopConversation, ShopMessage
from app.modules.catalog.models import Brand, Category, Product, ProductVariant, ProductImage, ProductModeration
from app.modules.inventory.models import Inventory, InventoryMovement
from app.modules.carts.models import Cart, CartItem
from app.modules.orders.models import Order, ShopOrder, OrderItem, OrderStatusHistory
from app.modules.payments.models import Payment
from app.modules.shipping.models import Shipment
from app.modules.reviews.models import ProductReview
from app.modules.notifications.models import UserNotification
from app.modules.admin.models import AuditLog
from app.modules.assistant.models import (
    AssistantConversation,
    AssistantMessage,
    AssistantTurnMetric,
)
from app.modules.recommendation.models import DatasetExtractionJob, TrainingJob
