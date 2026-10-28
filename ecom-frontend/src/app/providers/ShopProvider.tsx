import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { defaultVariant, type Product, type Variant, finalPrice } from '../../data/store';
import { useMarketplace } from './MarketplaceProvider';
import { useAuth } from './AuthProvider';

export type CartItem = { productId: number | string; variantId: string; quantity: number };
export type CartLine = CartItem & { key: string; product: Product; variant: Variant; unitPrice: number; lineTotal: number };
export type DemoOrder = {
  id: string;
  createdAt: string;
  addressId: string;
  shippingId: string;
  paymentId: string;
  voucherCode: string;
  subtotal: number;
  discount: number;
  shippingFee: number;
  total: number;
  lines: CartLine[];
  customerEmail?: string;
};

const CART_KEY = 'naoh:cart:v1';
const WISHLIST_KEY = 'naoh:wishlist:v1';
const ORDERS_KEY = 'naoh:orders:v1';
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

function loadWishlist(): Array<number | string> {
  const v = getStored(WISHLIST_KEY);
  return Array.isArray(v) ? v.filter((id): id is string | number => typeof id === 'string' || typeof id === 'number') : [];
}

const allOrders = (): DemoOrder[] => {
  const v = getStored(ORDERS_KEY);
  return Array.isArray(v) ? v : [];
};

const persist = (key: string, value: unknown) => {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* private mode */
  }
};

function readSelection(): string[] | null {
  try {
    const v = JSON.parse(sessionStorage.getItem(SELECTION_KEY) || 'null');
    return Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : null;
  } catch {
    return null;
  }
}

type ShopContextValue = {
  cartItems: CartItem[];
  cartLines: CartLine[];
  cartCount: number;
  addItem: (productId: number | string, quantity?: number, variantId?: string) => void;
  setQuantity: (key: string, quantity: number) => void;
  removeItems: (keys: string[]) => void;
  clearCart: () => void;
  wishlist: Array<number | string>;
  toggleWishlist: (id: number | string) => void;
  toast: string;
  notify: (message: string) => void;
  dismissToast: () => void;
  prepareCheckout: (keys: string[]) => void;
  selectedCheckoutLines: () => CartLine[];
  placeDemoOrder: (order: Omit<DemoOrder, 'id' | 'createdAt' | 'lines'>, lines: CartLine[]) => DemoOrder;
  getDemoOrder: (id: string) => DemoOrder | undefined;
  getDemoOrders: () => DemoOrder[];
};

const ShopContext = createContext<ShopContextValue | null>(null);

export function ShopProvider({ children }: { children: ReactNode }) {
  const market = useMarketplace();
  const auth = useAuth();
  const byId = (id: number | string) => market.products.find(p => String(p.id) === String(id));
  const [cartItems, setCartItems] = useState<CartItem[]>(loadCart);
  const [wishlist, setWishlist] = useState<Array<number | string>>(loadWishlist);
  const [toast, setToast] = useState('');

  useEffect(() => persist(CART_KEY, cartItems), [cartItems]);
  useEffect(() => persist(WISHLIST_KEY, wishlist), [wishlist]);
  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(() => setToast(''), 3400);
    return () => window.clearTimeout(t);
  }, [toast]);

  const cartLines = useMemo(() => cartItems.flatMap(item => {
    const product = byId(item.productId);
    const variant = product?.variants.find(v => v.id === item.variantId);
    if (!product || !variant || variant.stock <= 0) return [];
    const quantity = Math.min(item.quantity, variant.stock, 99);
    return [{
      ...item,
      quantity,
      key: cartItemKey(product.id, variant.id),
      product,
      variant,
      unitPrice: finalPrice(product, variant.id),
      lineTotal: finalPrice(product, variant.id) * quantity,
    }];
  }), [cartItems, market.products]);

  const addItem = (productId: number | string, quantity = 1, variantId?: string) => {
    const product = byId(productId);
    const variant = product?.variants.find(v => v.id === variantId) ?? (product && defaultVariant(product));
    if (!variant || !product || variant.stock <= 0) {
      setToast('Sản phẩm không khả dụng hoặc đã hết hàng');
      return;
    }
    setCartItems(previous => {
      const existing = previous.find(x => String(x.productId) === String(product.id) && x.variantId === variant.id);
      if (existing) {
        return previous.map(x => (String(x.productId) === String(product.id) && x.variantId === variant.id
          ? { ...x, quantity: Math.min(x.quantity + quantity, variant.stock, 99) }
          : x));
      }
      return [...previous, { productId: product.id, variantId: variant.id, quantity: Math.min(quantity, variant.stock, 99) }];
    });
    setToast('Đã thêm sản phẩm vào giỏ hàng');
  };

  const setQuantity = (key: string, quantity: number) => {
    setCartItems(previous => previous
      .map(item => {
        if (cartItemKey(item.productId, item.variantId) !== key) return item;
        const line = cartLines.find(x => x.key === key);
        const max = line?.variant.stock ?? 99;
        return { ...item, quantity: Math.min(Math.max(0, quantity), max) };
      })
      .filter(item => item.quantity > 0));
  };

  const removeItems = (keys: string[]) => {
    setCartItems(previous => previous.filter(x => !keys.includes(cartItemKey(x.productId, x.variantId))));
  };

  const clearCart = () => setCartItems([]);

  const toggleWishlist = (id: number | string) => {
    setWishlist(previous => {
      const strId = String(id);
      const exists = previous.some(x => String(x) === strId);
      const next = exists ? previous.filter(x => String(x) !== strId) : [...previous, id];
      setToast(exists ? 'Đã xóa khỏi danh sách yêu thích' : 'Đã thêm vào danh sách yêu thích');
      return next;
    });
  };

  const prepareCheckout = (keys: string[]) => {
    sessionStorage.setItem(SELECTION_KEY, JSON.stringify(keys));
  };

  const selectedCheckoutLines = (): CartLine[] => {
    const keys = readSelection();
    if (!keys || keys.length === 0) return cartLines;
    const filtered = cartLines.filter(line => keys.includes(line.key));
    return filtered.length > 0 ? filtered : cartLines;
  };

  const placeDemoOrder = (order: Omit<DemoOrder, 'id' | 'createdAt' | 'lines'>, lines: CartLine[]): DemoOrder => {
    const result: DemoOrder = {
      ...order,
      id: `DH${Date.now().toString().slice(-6)}`,
      createdAt: new Date().toISOString(),
      lines,
      customerEmail: auth.user?.email,
    };
    const nextOrders = [result, ...allOrders()];
    persist(ORDERS_KEY, nextOrders);
    removeItems(lines.map(line => line.key));
    return result;
  };

  const value: ShopContextValue = {
    cartItems,
    cartLines,
    cartCount: cartLines.reduce((n, line) => n + line.quantity, 0),
    addItem,
    setQuantity,
    removeItems,
    clearCart,
    wishlist,
    toggleWishlist,
    toast,
    notify: setToast,
    dismissToast: () => setToast(''),
    prepareCheckout,
    selectedCheckoutLines,
    placeDemoOrder,
    getDemoOrder: id => allOrders().find(o => o.id === id),
    getDemoOrders: () => allOrders(),
  };

  return <ShopContext.Provider value={value}>{children}</ShopContext.Provider>;
}

export function useShop() {
  const context = useContext(ShopContext);
  if (!context) throw new Error('useShop must be used within ShopProvider');
  return context;
}
