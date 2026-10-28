/**
 * useServerCart – hook đồng bộ giỏ hàng với backend API.
 * Dành cho user đã đăng nhập; không dùng localStorage.
 *
 * Khi user chưa đăng nhập, hook trả về trạng thái rỗng.
 */
import { useCallback, useEffect, useState } from "react";
import { cartService, ApiError } from "../lib/api";
import type { CartRead } from "../lib/api/services/cartService";

const EMPTY_CART: CartRead = { items: [], total: 0 };

export interface UseServerCartState {
  cart: CartRead;
  loading: boolean;
  error: string | null;
  addItem: (variantId: string, quantity?: number) => Promise<void>;
  updateItem: (itemId: string, quantity: number) => Promise<void>;
  removeItem: (itemId: string) => Promise<void>;
  refetch: () => void;
}

export function useServerCart(isAuthenticated: boolean): UseServerCartState {
  const [cart, setCart] = useState<CartRead>(EMPTY_CART);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  const refetch = useCallback(() => setTick((t) => t + 1), []);

  useEffect(() => {
    if (!isAuthenticated) {
      setCart(EMPTY_CART);
      return;
    }
    let cancelled = false;
    setLoading(true);
    cartService
      .getCart()
      .then((data: CartRead) => {
        if (!cancelled) setCart(data);
      })
      .catch((err: unknown) => {
        if (!cancelled)
          setError(err instanceof ApiError ? err.message : "Không thể tải giỏ hàng");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [isAuthenticated, tick]);

  const addItem = useCallback(
    async (variantId: string, quantity = 1) => {
      await cartService.addCartItem({ variant_id: variantId, quantity });
      refetch();
    },
    [refetch],
  );

  const updateItem = useCallback(
    async (itemId: string, quantity: number) => {
      await cartService.updateCartItem(itemId, { quantity });
      refetch();
    },
    [refetch],
  );

  const removeItem = useCallback(
    async (itemId: string) => {
      await cartService.deleteCartItem(itemId);
      refetch();
    },
    [refetch],
  );

  return { cart, loading, error, addItem, updateItem, removeItem, refetch };
}
