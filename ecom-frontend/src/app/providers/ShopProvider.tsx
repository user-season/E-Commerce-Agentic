import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { defaultVariant, type Product, type Variant, finalPrice } from '../../data/store';
import { useMarketplace } from './MarketplaceProvider';
import { useAuth } from './AuthProvider';
import { ApiError, cartService, usersService } from '../../lib/api';
import type { CartRead as ApiCartRead } from '../../lib/api/services/cartService';
import { mapCartLine } from '../../features/cart/utils/mapCartLine';
import {
  toast as toastStore,
  useToasts,
  type ToastOptions,
  type ToastVariant,
} from '../../lib/toast';

export type CartItem = { productId: number | string; variantId: string; quantity: number };
export type CartLine = CartItem & { key: string; cartItemId?: string; product: Product; variant: Variant; unitPrice: number; lineTotal: number };

const CART_KEY = 'naoh:cart:v1';
const LEGACY_WISHLIST_KEY = 'naoh:wishlist:v1';
const GUEST_WISHLIST_KEY = 'naoh:wishlist:guest:v1';
const LEGACY_ORDERS_KEY = 'naoh:orders:v1';
const SELECTION_KEY = 'naoh:checkout-selection:v1';

export const cartItemKey = (productId: number | string, variantId: string) => `${productId}::${variantId}`;

const getStored = (key: string): unknown => {
  try {
    return JSON.parse(localStorage.getItem(key) || 'null');
  } catch {
    return null;
  }
};

const validItem = (item: unknown): item is CartItem => {
  if (!item || typeof item !== 'object') return false;
  const v = item as Partial<CartItem>;
  if (!v.productId) return false;
  if (typeof v.variantId !== 'string' || typeof v.quantity !== 'number' || v.quantity <= 0) return false;
  return v.variantId.length > 0;
};

function loadCart(): CartItem[] {
  const value = getStored(CART_KEY);
  if (Array.isArray(value)) {
    return value.filter(validItem).map((v: CartItem) => ({ ...v, quantity: Math.min(v.quantity, 99) }));
  }
  return [];
}

function loadWishlist(key: string): Array<number | string> {
  const v = getStored(key);
  return Array.isArray(v) ? v.filter((id): id is string | number => typeof id === 'string' || typeof id === 'number') : [];
}

const persist = (key: string, value: unknown) => {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* private mode */
  }
};

function readSelection(key: string): string[] | null {
  try {
    const v = JSON.parse(sessionStorage.getItem(key) || 'null');
    return Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : null;
  } catch {
    return null;
  }
}

type ShopContextValue = {
  cartItems: CartItem[];
  cartLines: CartLine[];
  cartCount: number;
  cartLoading: boolean;
  cartError: string | null;
  isServerCart: boolean;
  addItem: (productId: number | string, quantity?: number, variantId?: string, product?: Product) => Promise<void>;
  setQuantity: (key: string, quantity: number) => Promise<void>;
  removeItems: (keys: string[]) => Promise<void>;
  clearCart: () => Promise<void>;
  refreshCart: () => Promise<void>;
  wishlist: Array<number | string>;
  toggleWishlist: (id: number | string) => void;
  followedShops: string[];
  followedShopsLoading: boolean;
  toggleFollowShop: (shopId: string, shopName?: string) => Promise<void>;
  toast: string;
  notify: (message: string, options?: ToastVariant | ToastOptions) => void;
  dismissToast: (id?: string) => void;
  prepareCheckout: (keys: string[]) => void;
  selectedCheckoutLines: () => CartLine[];
  clearSelectedCheckout: () => void;
};

const ShopContext = createContext<ShopContextValue | null>(null);

export function ShopProvider({ children }: { children: ReactNode }) {
  const market = useMarketplace();
  const auth = useAuth();
  const isServerCart = auth.status === 'authenticated';
  const byId = (id: number | string) => market.products.find(p => String(p.id) === String(id));
  const [cartItems, setCartItems] = useState<CartItem[]>(loadCart);
  const [serverCart, setServerCart] = useState<ApiCartRead>({ items: [], total: 0 });
  const [cartLoading, setCartLoading] = useState(false);
  const [cartError, setCartError] = useState<string | null>(null);
  const accountKey = isServerCart ? auth.user?.id ?? '' : '';
  const currentAccount = useRef(accountKey);
  currentAccount.current = accountKey;
  const [loadedAccount, setLoadedAccount] = useState<string | null>(null);
  const selectionKey = `${SELECTION_KEY}:${accountKey || 'guest'}`;
  const [selection, setSelection] = useState<{ key: string; keys: string[] | null } | null>(null);
  const selectionKeys = selection?.key === selectionKey ? selection.keys : readSelection(selectionKey);
  const [cartRevision] = useState(0);
  const [wishlist, setWishlist] = useState<Array<number | string>>(() => loadWishlist(GUEST_WISHLIST_KEY));
  const [serverWishlist, setServerWishlist] = useState<Array<number | string>>([]);
  const wishlistMutations = useRef(new Set<string>());
  const [wishlistAccount, setWishlistAccount] = useState<string | null>(null);
  const [serverFollowedShops, setServerFollowedShops] = useState<string[]>([]);
  const [followedShopsAccount, setFollowedShopsAccount] = useState<string | null>(null);
  const [followedShopsLoading, setFollowedShopsLoading] = useState(false);
  const followMutations = useRef(new Set<string>());
  const activeToasts = useToasts();
  const toast = activeToasts.find((item) => !item.closing)?.message ?? '';
  const notify = useCallback((message: string, options?: ToastVariant | ToastOptions) => {
    toastStore.notify(message, options);
  }, []);
  const dismissToast = useCallback((id?: string) => {
    toastStore.dismiss(id);
  }, []);
  const displayedWishlist = auth.status === 'authenticated'
    ? wishlistAccount === accountKey ? serverWishlist : []
    : auth.status === 'unauthenticated' ? wishlist : [];
  const displayedFollowedShops =
    auth.status === 'authenticated' && followedShopsAccount === accountKey
      ? serverFollowedShops
      : [];

  useEffect(() => {
    if (auth.status !== 'authenticated') {
      setServerCart({ items: [], total: 0 });
      setCartError(null);
      setLoadedAccount(null);
      setCartLoading(false);
      return;
    }
    let active = true;
    setCartLoading(true);
    cartService.getCart()
      .then((data) => { if (active) { setServerCart(data); setCartError(null); setLoadedAccount(accountKey); } })
      .catch((error: unknown) => {
        if (active) {
          const message = error instanceof ApiError ? error.message : 'Không thể tải giỏ hàng.';
          setCartError(message);
          toastStore.error(message, { id: 'cart-load-error' });
          setLoadedAccount(accountKey);
        }
      })
      .finally(() => { if (active) setCartLoading(false); });
    return () => { active = false; };
  }, [auth.status, accountKey, cartRevision]);

  // cartItems contains only the guest cart; authenticated data lives in serverCart.
  useEffect(() => persist(CART_KEY, cartItems), [cartItems]);
  const guestProductIds = [...new Set(cartItems.map((item) => item.productId))];
  const guestProductKey = isServerCart ? '' : JSON.stringify(guestProductIds);
  useEffect(() => {
    if (!guestProductIds.length || isServerCart) return;
    market.ensureProducts(guestProductIds)
      .catch(() => toastStore.error('Không thể tải sản phẩm trong giỏ hàng. Vui lòng thử lại.'));
  }, [guestProductKey, isServerCart, market.ensureProducts]);
  useEffect(() => persist(GUEST_WISHLIST_KEY, wishlist), [wishlist]);
  useEffect(() => {
    try {
      localStorage.removeItem(LEGACY_WISHLIST_KEY);
      localStorage.removeItem(LEGACY_ORDERS_KEY);
    } catch { /* storage may be unavailable */ }
  }, []);
  useEffect(() => {
    if (auth.status !== 'authenticated' || !accountKey) {
      setServerWishlist([]);
      setWishlistAccount(null);
      setServerFollowedShops([]);
      setFollowedShopsAccount(null);
      setFollowedShopsLoading(false);
      return;
    }
    let active = true;
    setServerWishlist([]);
    setWishlistAccount(null);
    setServerFollowedShops([]);
    setFollowedShopsAccount(null);
    setFollowedShopsLoading(true);
    usersService.listWishlist().then((ids) => {
      if (active) {
        setServerWishlist(ids);
        setWishlistAccount(accountKey);
      }
    }).catch((error: unknown) => {
      if (active) toastStore.error(error instanceof ApiError ? error.message : 'Không thể tải danh sách yêu thích.');
    });
    usersService.listFollowedShops().then((ids) => {
      if (active) {
        setServerFollowedShops(ids);
        setFollowedShopsAccount(accountKey);
      }
    }).catch(() => {
      if (active) {
        setServerFollowedShops([]);
        setFollowedShopsAccount(accountKey);
      }
    }).finally(() => {
      if (active) setFollowedShopsLoading(false);
    });
    return () => { active = false; };
  }, [auth.status, accountKey]);

  const cartLines = useMemo(() => isServerCart
    ? (loadedAccount === accountKey ? serverCart.items.map(mapCartLine) : [])
    : cartItems.flatMap(item => {
        const product = byId(item.productId);
        const variant = product?.variants.find(v => v.id === item.variantId);
        if (!product || !variant || variant.stock <= 0) return [];
        const quantity = Math.min(item.quantity, variant.stock, 99);
        return [{
          ...item,
          key: cartItemKey(product.id, variant.id),
          product,
          variant,
          unitPrice: finalPrice(product, variant.id),
          lineTotal: finalPrice(product, variant.id) * quantity,
          quantity,
        }];
      }), [isServerCart, loadedAccount, accountKey, serverCart.items, cartItems, market.products]);

  const fetchServerCart = useCallback(async (notifyOnError: boolean) => {
    if (auth.status !== 'authenticated') return;
    setCartLoading(true);
    try {
      const data = await cartService.getCart();
      if (currentAccount.current !== accountKey) return;
      setServerCart(data);
      setCartError(null);
      setLoadedAccount(accountKey);
    } catch (error) {
      if (currentAccount.current === accountKey) {
        const message = error instanceof ApiError ? error.message : 'Không thể tải giỏ hàng.';
        setCartError(message);
        if (notifyOnError) toastStore.error(message, { id: 'cart-load-error' });
        setLoadedAccount(accountKey);
      }
      throw error;
    } finally {
      if (currentAccount.current === accountKey) setCartLoading(false);
    }
  }, [auth.status, accountKey]);

  const refreshCart = useCallback(() => fetchServerCart(true), [fetchServerCart]);

  const mutateCart = useCallback(async (operation: () => Promise<unknown>) => {
    setCartError(null);
    try {
      await operation();
    } catch (error) {
      const message = error instanceof ApiError ? error.message : 'Không thể cập nhật giỏ hàng.';
      setCartError(message);
      toastStore.error(message);
      throw error;
    }
    // The mutation already succeeded. A failed GET must not invite duplicate writes.
    try { await fetchServerCart(false); }
    catch { toastStore.warning('Đã lưu thay đổi. Chưa đồng bộ được giỏ hàng; vui lòng tải lại giỏ.'); }
  }, [fetchServerCart]);

  const addItem = async (productId: number | string, quantity = 1, variantId?: string, productOverride?: Product) => {
    const product = productOverride ?? byId(productId);
    const variant = variantId
      ? product?.variants.find((item) => item.id === variantId)
      : product && defaultVariant(product);
    if (!variant || !product || variant.stock <= 0) {
      toastStore.warning('Sản phẩm không khả dụng hoặc đã hết hàng');
      return;
    }
    if (productOverride) {
      market.setProducts((current) => [
        productOverride,
        ...current.filter((item) => String(item.id) !== String(productOverride.id)),
      ]);
    }
    if (isServerCart) {
      await mutateCart(() => cartService.addCartItem({ variant_id: variant.id, quantity }));
    } else {
      setCartItems(previous => {
        const existing = previous.find(x => String(x.productId) === String(product.id) && x.variantId === variant.id);
        if (existing) return previous.map(x => (String(x.productId) === String(product.id) && x.variantId === variant.id
          ? { ...x, quantity: Math.min(x.quantity + quantity, variant.stock, 99) }
          : x));
        return [...previous, { productId: product.id, variantId: variant.id, quantity: Math.min(quantity, variant.stock, 99) }];
      });
    }
    toastStore.success('Đã thêm sản phẩm vào giỏ hàng');
  };

  const setQuantity = async (key: string, quantity: number) => {
    if (isServerCart) {
      const line = serverCart.items.find(item => item.id === key);
      if (!line) return;
      if (quantity <= 0) {
        await mutateCart(() => cartService.deleteCartItem(line.id));
        toastStore.info('Đã xóa sản phẩm khỏi giỏ hàng');
      } else {
        await mutateCart(() => cartService.updateCartItem(line.id, { quantity }));
      }
      return;
    }
    setCartItems(previous => previous
      .map(item => {
        if (cartItemKey(item.productId, item.variantId) !== key) return item;
        const line = cartLines.find(x => x.key === key);
        const max = line?.variant.stock ?? 99;
        return { ...item, quantity: Math.min(Math.max(0, quantity), max, 99) };
      })
      .filter(item => item.quantity > 0));
    if (quantity <= 0) {
      toastStore.info('Đã xóa sản phẩm khỏi giỏ hàng');
    }
  };

  const removeItems = async (keys: string[]) => {
    if (isServerCart) {
      const ids = serverCart.items.filter(item => keys.includes(item.id)).map(item => item.id);
      try {
        for (const id of ids) await cartService.deleteCartItem(id);
        await fetchServerCart(false);
      } catch (error) {
        toastStore.error(error instanceof ApiError ? error.message : 'Không thể xóa sản phẩm khỏi giỏ hàng.');
        throw error;
      }
      return;
    }
    setCartItems(previous => previous.filter(x => !keys.includes(cartItemKey(x.productId, x.variantId))));
  };

  const clearCart = async () => {
    if (isServerCart) {
      try {
        for (const item of serverCart.items) await cartService.deleteCartItem(item.id);
        await fetchServerCart(false);
        toastStore.info('Đã xóa toàn bộ sản phẩm khỏi giỏ hàng');
      } catch (error) {
        toastStore.error(error instanceof ApiError ? error.message : 'Không thể xóa toàn bộ giỏ hàng.');
        throw error;
      }
      return;
    }
    setCartItems([]);
    toastStore.info('Đã xóa toàn bộ sản phẩm khỏi giỏ hàng');
  };

  const toggleWishlist = async (id: number | string) => {
    const strId = String(id);
    if (!isServerCart) {
      const exists = wishlist.some(x => String(x) === strId);
      setWishlist(previous =>
        exists ? previous.filter(x => String(x) !== strId) : [...previous, id],
      );
      if (exists) {
        toastStore.info('Đã xóa khỏi danh sách yêu thích');
      } else {
        toastStore.success('Đã thêm vào danh sách yêu thích');
      }
      return;
    }
    if (wishlistAccount !== accountKey) return;
    if (wishlistMutations.current.has(strId)) return;
    wishlistMutations.current.add(strId);
    const exists = serverWishlist.some(x => String(x) === strId);
    try {
      if (exists) await usersService.removeWishlist(strId);
      else await usersService.addWishlist(strId);
      if (currentAccount.current !== accountKey) return;
      setServerWishlist(previous => exists
        ? previous.filter(x => String(x) !== strId)
        : [...previous, strId]);
      if (exists) {
        toastStore.info('Đã xóa khỏi danh sách yêu thích');
      } else {
        toastStore.success('Đã thêm vào danh sách yêu thích');
      }
    } catch (error) {
      if (currentAccount.current === accountKey) {
        toastStore.error(error instanceof ApiError ? error.message : 'Không thể cập nhật danh sách yêu thích.');
      }
    } finally {
      wishlistMutations.current.delete(strId);
    }
  };

  const toggleFollowShop = async (shopId: string, shopName?: string) => {
    if (!isServerCart) {
      toastStore.info('Vui lòng đăng nhập để theo dõi cửa hàng.');
      return;
    }
    if (followedShopsAccount !== accountKey) return;
    if (followMutations.current.has(shopId)) return;
    followMutations.current.add(shopId);
    const exists = serverFollowedShops.includes(shopId);
    try {
      if (exists) await usersService.unfollowShop(shopId);
      else await usersService.followShop(shopId);
      if (currentAccount.current !== accountKey) return;
      setServerFollowedShops((previous) =>
        exists ? previous.filter((id) => id !== shopId) : [...previous, shopId],
      );
      if (exists) {
        toastStore.info(shopName ? `Đã bỏ theo dõi ${shopName}.` : 'Đã bỏ theo dõi cửa hàng.');
      } else {
        toastStore.success(shopName ? `Đã theo dõi ${shopName}.` : 'Đã theo dõi cửa hàng.');
      }
    } catch (error) {
      if (currentAccount.current === accountKey) {
        toastStore.error(
          error instanceof ApiError ? error.message : 'Không thể cập nhật trạng thái theo dõi cửa hàng.',
        );
      }
    } finally {
      followMutations.current.delete(shopId);
    }
  };

  const prepareCheckout = (keys: string[]) => {
    setSelection({ key: selectionKey, keys });
    try { sessionStorage.setItem(selectionKey, JSON.stringify(keys)); } catch { /* in-memory selection still works */ }
  };

  const selectedCheckoutLines = (): CartLine[] => {
    if (selectionKeys === null) return cartLines;
    return cartLines.filter(line => selectionKeys.includes(line.key));
  };

  const clearSelectedCheckout = () => {
    setSelection({ key: selectionKey, keys: [] });
    try { sessionStorage.removeItem(selectionKey); } catch { /* storage may be unavailable */ }
  };

  const value: ShopContextValue = {
    cartItems,
    cartLines,
    cartCount: cartLines.reduce((n, line) => n + line.quantity, 0),
    cartLoading: auth.status === 'loading' || cartLoading || (isServerCart && loadedAccount !== accountKey),
    cartError,
    isServerCart,
    addItem,
    setQuantity,
    removeItems,
    clearCart,
    refreshCart,
    wishlist: displayedWishlist,
    toggleWishlist,
    followedShops: displayedFollowedShops,
    followedShopsLoading: auth.status === 'loading' || followedShopsLoading,
    toggleFollowShop,
    toast,
    notify,
    dismissToast,
    prepareCheckout,
    selectedCheckoutLines,
    clearSelectedCheckout,
  };

  return <ShopContext.Provider value={value}>{children}</ShopContext.Provider>;
}

export function useShop() {
  const context = useContext(ShopContext);
  if (!context) throw new Error('useShop must be used within ShopProvider');
  return context;
}
