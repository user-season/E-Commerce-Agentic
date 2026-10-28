import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type Dispatch,
  type ReactNode,
  type SetStateAction,
} from "react";
import { catalogService, apiGet } from "../../lib/api";
import type {
  Address,
  Audit,
  Customer,
  Message,
  Notice,
  ProductStatus,
  ReturnTicket,
  Review,
  Shop,
  Staff,
  Voucher,
} from "../../data/marketplace";
import type { Product } from "../../data/store";

export type MarketplaceContextValue = {
  products: Product[];
  setProducts: Dispatch<SetStateAction<Product[]>>;
  productStatuses: Record<string | number, ProductStatus>;
  setProductStatuses: Dispatch<
    SetStateAction<Record<string | number, ProductStatus>>
  >;
  publicProducts: Product[];
  shops: Shop[];
  setShops: Dispatch<SetStateAction<Shop[]>>;
  customers: Customer[];
  setCustomers: Dispatch<SetStateAction<Customer[]>>;
  staff: Staff[];
  setStaff: Dispatch<SetStateAction<Staff[]>>;
  reviews: Review[];
  setReviews: Dispatch<SetStateAction<Review[]>>;
  returns: ReturnTicket[];
  setReturns: Dispatch<SetStateAction<ReturnTicket[]>>;
  vouchers: Voucher[];
  setVouchers: Dispatch<SetStateAction<Voucher[]>>;
  messages: Message[];
  setMessages: Dispatch<SetStateAction<Message[]>>;
  notifications: Notice[];
  setNotifications: Dispatch<SetStateAction<Notice[]>>;
  addresses: Address[];
  setAddresses: Dispatch<SetStateAction<Address[]>>;
  searchHistory: string[];
  setSearchHistory: Dispatch<SetStateAction<string[]>>;
  followedShops: string[];
  setFollowedShops: Dispatch<SetStateAction<string[]>>;
  savedVouchers: string[];
  setSavedVouchers: Dispatch<SetStateAction<string[]>>;
  orderStatuses: Record<string, string>;
  setOrderStatuses: Dispatch<SetStateAction<Record<string, string>>>;
  audit: Audit[];
  record: (action: string, actor?: string) => void;
  categories: string[];
  setCategories: Dispatch<SetStateAction<string[]>>;
  brands: string[];
  setBrands: Dispatch<SetStateAction<string[]>>;
  platformNotice: string;
  setPlatformNotice: Dispatch<SetStateAction<string>>;
  refreshData: () => Promise<void>;
};

const Context = createContext<MarketplaceContextValue | null>(null);

/**
 * MarketplaceProvider – Nạp dữ liệu thực tế từ database qua FastAPI backend.
 * Toàn bộ dữ liệu mock đã được gỡ bỏ; nếu DB không có dữ liệu, các danh sách sẽ để trống [].
 */
export function MarketplaceProvider({ children }: { children: ReactNode }) {
  const [products, setProducts] = useState<Product[]>([]);
  const [productStatuses, setProductStatuses] = useState<
    Record<string | number, ProductStatus>
  >({});
  const [shops, setShops] = useState<Shop[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [staff, setStaff] = useState<Staff[]>([]);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [returns, setReturns] = useState<ReturnTicket[]>([]);
  const [vouchers, setVouchers] = useState<Voucher[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [notifications, setNotifications] = useState<Notice[]>([]);
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [searchHistory, setSearchHistory] = useState<string[]>([]);
  const [followedShops, setFollowedShops] = useState<string[]>([]);
  const [savedVouchers, setSavedVouchers] = useState<string[]>([]);
  const [orderStatuses, setOrderStatuses] = useState<Record<string, string>>(
    {},
  );
  const [audit, setAudit] = useState<Audit[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [brands, setBrands] = useState<string[]>([]);
  const [platformNotice, setPlatformNotice] = useState<string>("");

  const refreshData = useCallback(async () => {
    // Xóa bộ nhớ đệm mock cũ khỏi localStorage
    try {
      const keys = [
        "products:v2",
        "shops:v1",
        "customers:v1",
        "staff:v1",
        "reviews:v1",
        "vouchers:v1",
        "messages:v1",
        "notifications:v1",
        "addresses:v1",
        "categories:v1",
        "brands:v1",
        "product-status:v1",
      ];
      keys.forEach((k) => localStorage.removeItem(`naoh:ui:${k}`));
    } catch {
      // Bỏ qua khi ở private mode
    }

    try {
      const [catRes, brandRes, prodRes, shopRes] = await Promise.allSettled([
        catalogService.listCategories(),
        catalogService.listBrands(),
        catalogService.listProducts(),
        apiGet<
          Array<{
            id: string;
            name: string;
            owner_id: string;
            slug: string;
            status: string;
          }>
        >("/shops"),
      ]);

      const catMap = new Map<string, string>();
      if (catRes.status === "fulfilled" && Array.isArray(catRes.value)) {
        setCategories(catRes.value.map((c) => c.name));
        catRes.value.forEach((c) => catMap.set(c.id, c.name));
      }

      if (brandRes.status === "fulfilled" && Array.isArray(brandRes.value)) {
        setBrands(brandRes.value.map((b) => b.name));
      }

      if (prodRes.status === "fulfilled" && Array.isArray(prodRes.value)) {
        const mapped: Product[] = prodRes.value.map((p) => ({
          id: p.id,
          slug: p.slug,
          name: p.name,
          category: catMap.get(p.category_id) || "",
          brand: p.shop_name || "NAOH",
          image:
            p.thumbnail_url ||
            "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=800&q=85",
          gallery: p.thumbnail_url ? [p.thumbnail_url] : [],
          price: p.min_price || 0,
          rating: 5,
          reviews: 0,
          createdAt: new Date().toISOString(),
          sellerId: p.shop_id,
          description: "",
          highlights: [],
          specifications: [],
          variants: [
            { id: "standard", label: "Tiêu chuẩn", priceDelta: 0, stock: 10 },
          ],
        }));
        setProducts(mapped);
      }

      if (shopRes.status === "fulfilled" && Array.isArray(shopRes.value)) {
        setShops(
          shopRes.value.map((s) => ({
            id: s.id,
            name: s.name,
            owner: s.owner_id,
            email: "",
            description: "",
            status: s.status as any,
            rating: 5,
            logo: "",
            banner: "",
            policy: "",
            pickup: "",
          })),
        );
      }
    } catch {
      // Backend chưa có dữ liệu hoặc không kết nối -> để trống danh sách
    }
  }, []);

  useEffect(() => {
    refreshData();
  }, [refreshData]);

  const publicProducts = useMemo(() => products, [products]);

  const record = (action: string, actor = "user") =>
    setAudit((p) =>
      [
        {
          id: String(Date.now()) + Math.random(),
          action,
          actor,
          time: new Date().toISOString(),
        },
        ...p,
      ].slice(0, 200),
    );

  return (
    <Context.Provider
      value={{
        products,
        setProducts,
        productStatuses,
        setProductStatuses,
        publicProducts,
        shops,
        setShops,
        customers,
        setCustomers,
        staff,
        setStaff,
        reviews,
        setReviews,
        returns,
        setReturns,
        vouchers,
        setVouchers,
        messages,
        setMessages,
        notifications,
        setNotifications,
        addresses,
        setAddresses,
        searchHistory,
        setSearchHistory,
        followedShops,
        setFollowedShops,
        savedVouchers,
        setSavedVouchers,
        orderStatuses,
        setOrderStatuses,
        audit,
        record,
        categories,
        setCategories,
        brands,
        setBrands,
        platformNotice,
        setPlatformNotice,
        refreshData,
      }}
    >
      {children}
    </Context.Provider>
  );
}

export function useMarketplace() {
  const c = useContext(Context);
  if (!c) throw new Error("MarketplaceProvider missing");
  return c;
}
