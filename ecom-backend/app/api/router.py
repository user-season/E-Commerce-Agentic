from fastapi import APIRouter

from app.modules.admin.router import router as admin_router
from app.modules.admin.training_router import router as admin_training_router
from app.modules.admin.dataset_extraction_router import router as admin_dataset_extraction_router
from app.modules.auth.auth_router import router as auth_router
from app.modules.carts.router import router as carts_router
from app.modules.catalog.router import router as catalog_router
from app.modules.inventory.router import router as inventory_router
from app.modules.orders.router import router as orders_router
from app.modules.reviews.router import router as reviews_router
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
    admin_router,
    admin_training_router,
    admin_dataset_extraction_router,
):
    api_router.include_router(router)
