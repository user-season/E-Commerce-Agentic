import { createBrowserRouter } from "react-router";
import { StorefrontLayout } from "./layouts/StorefrontLayout";
import { WorkspaceLayout } from "../features/marketplace/components/WorkspaceLayout";
import { customerNav, sellerNav, adminNav } from "../data/navigation";
import { RequireCustomerAuth } from "./router/RequireCustomerAuth";
import { RequireSellerAuth } from "./router/RequireSellerAuth";
import { RequireAdminAuth } from "./router/RequireAdminAuth";
import ForbiddenPage from "../pages/ForbiddenPage";
import HomePage from "../pages/HomePage";
import ProductListingPage from "../pages/ProductListingPage";
import ShopListingPage from "../pages/ShopListingPage";
import ProductDetailPage from "../pages/ProductDetailPage";
import CartPage from "../pages/CartPage";
import CheckoutPage from "../pages/CheckoutPage";
import OrderSuccessPage from "../pages/OrderSuccessPage";
import NotFoundPage from "../pages/NotFoundPage";
import LoginPage from "../pages/auth/LoginPage";
import RegisterPage from "../pages/auth/RegisterPage";
import ForgotPasswordPage from "../pages/auth/ForgotPasswordPage";
import {
  ShopDetailPage,
  PromotionsPage,
  VerifyEmailPage,
} from "../pages/PublicExtrasPages";
import AccountOverviewPage from "../pages/customer/AccountOverviewPage";
import {
  ProfilePage,
  SecurityPage,
  AddressPage,
  DeleteDemoAccountPage,
} from "../pages/customer/ProfilePages";
import {
  OrdersPage,
  OrderDetailAccountPage,
  ReturnsPage,
  CustomerReviewsPage,
} from "../pages/customer/OrdersPages";
import {
  WishlistPage,
  FollowingPage,
  SearchHistoryPage,
  VoucherPage,
  LoyaltyPage,
  NotificationsPage,
  CustomerMessagesPage,
} from "../pages/customer/CustomerExtrasPages";
import SellerOverviewPage from "../pages/seller/SellerOverviewPage";
import {
  SellerRegistrationPage,
  SellerShopSettingsPage,
  SellerStaffPage,
} from "../pages/seller/SellerShopPages";
import {
  SellerProductsPage,
  SellerProductFormPage,
} from "../pages/seller/SellerProductsPages";
import {
  SellerOrdersPage,
  SellerReturnsPage,
  SellerVoucherPage,
  SellerReviewsPage,
  SellerMessagesPage,
} from "../pages/seller/SellerOperationsPages";
import AdminOverviewPage from "../pages/admin/AdminOverviewPage";
import {
  AdminCustomerDetailPage,
  AdminShopDetailPage,
  AdminProductDetailPage,
  AdminSellerApplicationDetailPage,
} from "../pages/admin/AdminDetailPages";
import {
  AdminCustomersPage,
  AdminSellersPage,
  AdminSellerApprovalsPage,
} from "../pages/admin/AdminPeoplePages";
import {
  AdminModerationPage,
  AdminCatalogPage,
  AdminReviewReportsPage,
} from "../pages/admin/AdminCatalogPages";
import {
  AdminOrdersPage,
  AdminSystemPage,
  AdminAuditPage,
} from "../pages/admin/AdminOperationsPages";
import AdminRecommendationPage from "../pages/admin/AdminRecommendationPage";
import AdminAiAnalyticsPage from "../pages/admin/AdminAiAnalyticsPage";
const customerLayout = (
  <RequireCustomerAuth>
    <WorkspaceLayout
      type="customer"
      title="Tài khoản của bạn"
      description="Theo dõi đơn hàng, ưu đãi và thông tin cá nhân."
      nav={customerNav}
    />
  </RequireCustomerAuth>
);

const sellerLayout = (
  <RequireSellerAuth>
    <WorkspaceLayout
      type="seller"
      title="Seller Center"
      description="Quản lý cửa hàng và sản phẩm từ cơ sở dữ liệu."
      nav={sellerNav}
    />
  </RequireSellerAuth>
);

const adminLayout = (
  <RequireAdminAuth>
    <WorkspaceLayout
      type="admin"
      title="Administration"
      description="Điều hành và kiểm duyệt toàn hệ thống NAOH."
      nav={adminNav}
    />
  </RequireAdminAuth>
);

export const router = createBrowserRouter([
  {
    path: "/admin",
    element: adminLayout,
    children: [
      { index: true, Component: AdminOverviewPage },
      { path: "customers", Component: AdminCustomersPage },
      { path: "sellers", Component: AdminSellersPage },
      { path: "seller-approvals", Component: AdminSellerApprovalsPage },
      { path: "moderation", Component: AdminModerationPage },
      { path: "customers/:id", Component: AdminCustomerDetailPage },
      { path: "sellers/:id", Component: AdminShopDetailPage },
      { path: "seller-approvals/:id", Component: AdminSellerApplicationDetailPage },
      { path: "moderation/:id", Component: AdminProductDetailPage },
      { path: "catalog", Component: AdminCatalogPage },
      { path: "orders", Component: AdminOrdersPage },
      { path: "reviews", Component: AdminReviewReportsPage },
      { path: "system", Component: AdminSystemPage },
      { path: "recommendation", Component: AdminRecommendationPage },
      { path: "ai-analytics", Component: AdminAiAnalyticsPage },
      { path: "audit", Component: AdminAuditPage },
    ],
  },
  {
    path: "/",
    Component: StorefrontLayout,
    children: [
      { index: true, Component: HomePage },
      { path: "products", Component: ProductListingPage },
      { path: "products/:productId", Component: ProductDetailPage },
      { path: "shops", Component: ShopListingPage },
      { path: "shops/:shopId", Component: ShopDetailPage },
      { path: "promotions", Component: PromotionsPage },
      { path: "flash-sale", Component: PromotionsPage },
      { path: "cart", Component: CartPage },
      {
        path: "checkout",
        element: (
          <RequireCustomerAuth>
            <CheckoutPage />
          </RequireCustomerAuth>
        ),
      },
      { path: "orders/:orderId/success", Component: OrderSuccessPage },
      { path: "auth/login", Component: LoginPage },
      { path: "auth/register", Component: RegisterPage },
      { path: "auth/forgot-password", Component: ForgotPasswordPage },
      { path: "auth/verify-email", Component: VerifyEmailPage },
      { path: "forbidden", Component: ForbiddenPage },
      {
        path: "account",
        element: customerLayout,
        children: [
          { index: true, Component: AccountOverviewPage },
          { path: "profile", Component: ProfilePage },
          { path: "security", Component: SecurityPage },
          { path: "addresses", Component: AddressPage },
          { path: "orders", Component: OrdersPage },
          { path: "orders/:id", Component: OrderDetailAccountPage },
          { path: "returns", Component: ReturnsPage },
          { path: "reviews", Component: CustomerReviewsPage },
          { path: "wishlist", Component: WishlistPage },
          { path: "followed-shops", Component: FollowingPage },
          { path: "search-history", Component: SearchHistoryPage },
          { path: "vouchers", Component: VoucherPage },
          { path: "loyalty", Component: LoyaltyPage },
          { path: "notifications", Component: NotificationsPage },
          { path: "messages", Component: CustomerMessagesPage },
          { path: "delete", Component: DeleteDemoAccountPage },
        ],
      },
      {
        path: "seller",
        element: sellerLayout,
        children: [
          { index: true, Component: SellerOverviewPage },
          { path: "register", Component: SellerRegistrationPage },
          { path: "shop", Component: SellerShopSettingsPage },
          { path: "staff", Component: SellerStaffPage },
          { path: "products", Component: SellerProductsPage },
          { path: "products/new", Component: SellerProductFormPage },
          { path: "products/:id/edit", Component: SellerProductFormPage },
          { path: "orders", Component: SellerOrdersPage },
          { path: "returns", Component: SellerReturnsPage },
          { path: "vouchers", Component: SellerVoucherPage },
          { path: "reviews", Component: SellerReviewsPage },
          { path: "messages", Component: SellerMessagesPage },
        ],
      },
      { path: "*", Component: NotFoundPage },
    ],
  },
]);
