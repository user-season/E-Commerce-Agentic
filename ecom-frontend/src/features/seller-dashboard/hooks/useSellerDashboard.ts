import { useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  sellerService,
  type LowStockItemRead,
  type SellerAnalyticsRead,
  type ShopOrderRead,
  type ShopRead,
} from "../../../lib/api";
import { adjustSellerStock } from "../../../lib/api/services/sellerProductsService";

export type SellerDayWindow = 7 | 30 | 90;

export const DEFAULT_LOW_STOCK_THRESHOLD = 5;
export const DEFAULT_RESTOCK_REASON = "Nhập bổ sung tồn kho từ Seller Dashboard";

export interface SellerDashboardFeedback {
  kind: "success" | "error";
  text: string;
}

function toErrorMessage(cause: unknown, fallback: string): string {
  if (cause instanceof ApiError) return cause.message;
  if (cause instanceof Error && cause.message) return cause.message;
  return fallback;
}

export function useSellerDashboard() {
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [selectedShopId, setSelectedShopId] = useState<string>("");
  const [shopsLoading, setShopsLoading] = useState(true);
  const [shopsError, setShopsError] = useState<string | null>(null);

  const [days, setDays] = useState<SellerDayWindow>(30);
  const [analytics, setAnalytics] = useState<SellerAnalyticsRead | null>(null);
  const [lowStock, setLowStock] = useState<LowStockItemRead[]>([]);
  const [pendingOrders, setPendingOrders] = useState<ShopOrderRead[]>([]);
  const [pendingOrdersTotal, setPendingOrdersTotal] = useState(0);

  const [dashboardLoading, setDashboardLoading] = useState(false);
  const [analyticsError, setAnalyticsError] = useState<string | null>(null);
  const [lowStockError, setLowStockError] = useState<string | null>(null);
  const [pendingOrdersError, setPendingOrdersError] = useState<string | null>(null);

  const [workingOrderId, setWorkingOrderId] = useState<string | null>(null);
  const [workingVariantId, setWorkingVariantId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<SellerDashboardFeedback | null>(null);

  const [shopsReloadKey, setShopsReloadKey] = useState(0);
  const [dataReloadKey, setDataReloadKey] = useState(0);
  const requestSeq = useRef(0);
  const orderActionLock = useRef(false);
  const stockActionLock = useRef(false);

  useEffect(() => {
    let cancelled = false;
    setShopsLoading(true);
    setShopsError(null);

    sellerService
      .getMyShops()
      .then((items) => {
        if (cancelled) return;
        setShops(items);
        setSelectedShopId((current) =>
          items.some((shop) => shop.id === current) ? current : items[0]?.id ?? "",
        );
      })
      .catch((cause: unknown) => {
        if (cancelled) return;
        setShops([]);
        setSelectedShopId("");
        setShopsError(toErrorMessage(cause, "Không thể tải danh sách gian hàng."));
      })
      .finally(() => {
        if (!cancelled) setShopsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [shopsReloadKey]);

  useEffect(() => {
    if (!selectedShopId) {
      setAnalytics(null);
      setLowStock([]);
      setPendingOrders([]);
      setPendingOrdersTotal(0);
      setAnalyticsError(null);
      setLowStockError(null);
      setPendingOrdersError(null);
      setDashboardLoading(false);
      return;
    }

    const seq = ++requestSeq.current;
    let cancelled = false;
    setDashboardLoading(true);
    setAnalyticsError(null);
    setLowStockError(null);
    setPendingOrdersError(null);

    Promise.allSettled([
      sellerService.getShopAnalytics(selectedShopId, days, DEFAULT_LOW_STOCK_THRESHOLD),
      sellerService.getShopLowStock(selectedShopId, DEFAULT_LOW_STOCK_THRESHOLD, 8),
      sellerService.getShopOrders(selectedShopId, 1, 5, "PENDING"),
    ])
      .then(([analyticsRes, lowStockRes, pendingRes]) => {
        if (cancelled || seq !== requestSeq.current) return;

        if (analyticsRes.status === "fulfilled") {
          setAnalytics(analyticsRes.value);
        } else {
          setAnalytics(null);
          setAnalyticsError(
            toErrorMessage(analyticsRes.reason, "Không thể tải thống kê gian hàng."),
          );
        }

        if (lowStockRes.status === "fulfilled") {
          setLowStock(lowStockRes.value);
        } else {
          setLowStock([]);
          setLowStockError(
            toErrorMessage(lowStockRes.reason, "Không thể tải danh sách tồn kho thấp."),
          );
        }

        if (pendingRes.status === "fulfilled") {
          setPendingOrders(pendingRes.value.items);
          setPendingOrdersTotal(pendingRes.value.total);
        } else {
          setPendingOrders([]);
          setPendingOrdersTotal(0);
          setPendingOrdersError(
            toErrorMessage(pendingRes.reason, "Không thể tải danh sách đơn chờ xác nhận."),
          );
        }
      })
      .finally(() => {
        if (!cancelled && seq === requestSeq.current) {
          setDashboardLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [selectedShopId, days, dataReloadKey]);

  const activeShop = shops.find((shop) => shop.id === selectedShopId) ?? shops[0] ?? null;

  const refresh = useCallback(() => {
    if (shopsError || shops.length === 0) {
      setShopsReloadKey((key) => key + 1);
    } else {
      setDataReloadKey((key) => key + 1);
    }
  }, [shopsError, shops.length]);

  const confirmOrder = useCallback(
    async (orderId: string, orderNumber?: string) => {
      if (orderActionLock.current) return;
      orderActionLock.current = true;
      setWorkingOrderId(orderId);
      setFeedback(null);
      try {
        await sellerService.advanceShopOrder(orderId);
        setFeedback({
          kind: "success",
          text: orderNumber
            ? `Đã xác nhận đơn hàng ${orderNumber}.`
            : "Đã xác nhận đơn hàng thành công.",
        });
        setDataReloadKey((key) => key + 1);
      } catch (cause) {
        setFeedback({
          kind: "error",
          text: toErrorMessage(cause, "Không thể xác nhận đơn hàng."),
        });
      } finally {
        orderActionLock.current = false;
        setWorkingOrderId(null);
      }
    },
    [],
  );

  const restockVariant = useCallback(
    async (variantId: string, sku: string, delta: number, reason = DEFAULT_RESTOCK_REASON) => {
      if (stockActionLock.current) return;
      if (!Number.isInteger(delta) || delta <= 0) {
        setFeedback({
          kind: "error",
          text: "Số lượng nhập thêm phải là số nguyên dương lớn hơn 0.",
        });
        return;
      }
      stockActionLock.current = true;
      setWorkingVariantId(variantId);
      setFeedback(null);
      try {
        await adjustSellerStock(variantId, delta, reason);
        setFeedback({
          kind: "success",
          text: `Đã nhập thêm +${delta} sản phẩm cho SKU ${sku}.`,
        });
        setDataReloadKey((key) => key + 1);
      } catch (cause) {
        setFeedback({
          kind: "error",
          text: toErrorMessage(cause, `Không thể nhập thêm tồn kho cho SKU ${sku}.`),
        });
      } finally {
        stockActionLock.current = false;
        setWorkingVariantId(null);
      }
    },
    [],
  );

  const clearFeedback = useCallback(() => setFeedback(null), []);

  return {
    shops,
    activeShop,
    selectedShopId,
    setSelectedShopId,
    shopsLoading,
    shopsError,
    days,
    setDays,
    analytics,
    lowStock,
    pendingOrders,
    pendingOrdersTotal,
    dashboardLoading,
    analyticsError,
    lowStockError,
    pendingOrdersError,
    workingOrderId,
    workingVariantId,
    feedback,
    clearFeedback,
    refresh,
    confirmOrder,
    restockVariant,
  };
}
