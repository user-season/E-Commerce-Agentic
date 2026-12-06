from fastapi import APIRouter

from app.modules.admin.router import router as admin_router
from app.modules.assistant.gateway_router import router as assistant_gateway_router
from app.modules.assistant.router import router as assistant_router
from app.modules.auth.auth_router import router as auth_router
from app.modules.carts.router import router as carts_router
from app.modules.catalog.router import router as catalog_router
from app.modules.inventory.router import router as inventory_router
from app.modules.recommendation.router import customer_router as recommendations_router
from app.modules.recommendation.router import router as recommendation_admin_router
from app.modules.notifications.router import router as notifications_router
from app.modules.orders.router import router as orders_router
from app.modules.reviews.router import router as reviews_router
from app.modules.reviews.router import seller_router as seller_reviews_router
from app.modules.sellers.seller_router import router as sellers_router
from app.modules.users.user_router import router as users_router

api_router = APIRouter()
for router in (
    auth_router,
    users_router,
    sellers_router,
    catalog_router,
    inventory_router,
    carts_router,
    orders_router,
    reviews_router,
    seller_reviews_router,
    notifications_router,
    admin_router,
    assistant_router,
    assistant_gateway_router,
    recommendation_admin_router,
    recommendations_router,
):
    api_router.include_router(router)
