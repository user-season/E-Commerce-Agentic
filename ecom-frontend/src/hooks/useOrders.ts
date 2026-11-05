/**
 * useOrders – hook lấy danh sách đơn hàng và chi tiết đơn hàng.
 */
import { useCallback, useEffect, useState } from "react";
import { ordersService, ApiError } from "../lib/api";
import type { OrderDetail, OrderSummary } from "../lib/api/services/ordersService";

export interface UseOrdersState {
  orders: OrderSummary[];
  loading: boolean;
  error: string | null;
  refetch: () => void;
}

/** Hook lấy danh sách đơn hàng của user. */
export function useOrders(isAuthenticated: boolean): UseOrdersState {
  const [orders, setOrders] = useState<OrderSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  const refetch = useCallback(() => setTick((t) => t + 1), []);

  useEffect(() => {
    if (!isAuthenticated) return;
    let cancelled = false;
    setLoading(true);
    ordersService
      .listOrders()
      .then((data: OrderSummary[]) => {
        if (!cancelled) setOrders(data);
      })
      .catch((err: unknown) => {
        if (!cancelled)
          setError(err instanceof ApiError ? err.message : "Không thể tải đơn hàng");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [isAuthenticated, tick]);

  return { orders, loading, error, refetch };
}

export interface UseOrderDetailState {
  order: OrderDetail | null;
  loading: boolean;
  error: string | null;
  refetch: () => void;
}

/** Hook lấy chi tiết một đơn hàng. */
export function useOrderDetail(
  orderId: string | undefined,
  isAuthenticated: boolean,
): UseOrderDetailState {
  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const refetch = useCallback(() => setTick((value) => value + 1), []);

  useEffect(() => {
    if (!orderId || !isAuthenticated) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    setOrder(null);
    ordersService
      .getOrder(orderId)
      .then((data: OrderDetail) => {
        if (!cancelled) setOrder(data);
      })
      .catch((err: unknown) => {
        if (!cancelled)
          setError(
            err instanceof ApiError ? err.message : "Không thể tải chi tiết đơn hàng",
          );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [orderId, isAuthenticated, tick]);

  return { order, loading, error, refetch };
}
