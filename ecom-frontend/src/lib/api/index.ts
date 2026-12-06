/**
 * Public barrel export cho toàn bộ API layer.
 * Import từ đây thay vì import trực tiếp từng file.
 *
 * @example
 * import { authService, catalogService, adminService, sellerService } from '@/lib/api';
 */
export { ApiError } from "./errors";
export { tokenStore } from "./tokenStore";
export { API_BASE_URL } from "./config";
export { apiGet } from "./client";

export type {
  AdminDashboard,
  SystemHealth,
  AdminOrderRead,
  AdminOrderPage,
  AdminUserRead,
  AdminShopRead,
  ProductModerationItem,
  AuditLogRead,
  AuditLogPage,
  AuditLogQuery,
  AiModeFilter,
  AiStatusFilter,
  AiDailyPoint,
  AdminAiOverview,
  AdminAiTurnRead,
  AdminAiTurnPage,
  AdminAiTurnsQuery,
  TrainingJobCreate,
  TrainingJobEvent,
  TrainingJobRead,
  DatasetExtractionCreate,
  DatasetExtractionRead,
  RecommendationModelSummary,
  ActiveDeploymentRead,
} from "./services/adminService";
export type {
  SellerApplicationRead,
  ShopRead,
  SellerOrderStatus,
  SellerDailyPointRead,
  TopSellingProductRead,
  LowRatedProductRead,
  SellerAnalyticsRead,
  LowStockItemRead,
  ShopOrderRead,
  ShopOrderPage,
} from "./services/sellerService";
export type { AddressRead } from "./services/usersService";
export type {
  ReviewCreate,
  ReviewRead,
  PublicReview,
  PublicReviewPage,
  ReviewCandidate,
  ReviewCandidatePage,
  SellerReviewRead,
  SellerReviewPage,
  SellerReviewQuery,
} from "./services/reviewsService";
export type {
  NotificationRead,
  NotificationPage,
  NotificationQuery,
  MarkAllReadResponse,
} from "./services/notificationsService";

export * as authService from "./services/authService";
export * as catalogService from "./services/catalogService";
export * as cartService from "./services/cartService";
export * as ordersService from "./services/ordersService";
export * as usersService from "./services/usersService";
export * as reviewsService from "./services/reviewsService";
export * as notificationsService from "./services/notificationsService";
export * as recommendationService from "./services/recommendationService";
export type { CustomerRecommendations, RecommendationItem } from "./services/recommendationService";
export * as adminService from "./services/adminService";
export * as sellerService from "./services/sellerService";
