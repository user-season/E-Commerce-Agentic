import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type Dispatch,
  type ReactNode,
  type SetStateAction,
} from "react";
import { catalogService, apiGet } from "../../lib/api";
import { loadInitialListingProducts, mapListingSummary, mapProductDetail } from "./marketplaceCatalog";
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
  ensureProducts: (ids: Array<number | string>) => Promise<Product[]>;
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
  categoryNamesById: Record<string, string>;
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
  const [categoryNamesById, setCategoryNamesById] = useState<Record<string, string>>({});
  const [brands, setBrands] = useState<string[]>([]);
  const [platformNotice, setPlatformNotice] = useState<string>("");
  const productsRef = useRef(products);
  const productRequests = useRef(new Map<string, Promise<Product>>());
  productsRef.current = products;

  const ensureProducts = useCallback(async (ids: Array<number | string>) => {
    const requestedIds = [...new Set(ids.map(String))];
    const pending = requestedIds.map((id) => {
      const cached = productsRef.current.find((product) => String(product.id) === id);
      if (cached && !cached.summaryOnly) return Promise.resolve(cached);
      const existing = productRequests.current.get(id);
      if (existing) return existing;
      const request = catalogService.getProduct(id)
        .then((detail) => mapProductDetail(detail, new Map(Object.entries(categoryNamesById))))
        .then((product) => {
          const current = productsRef.current;
          if (!current.some((item) => String(item.id) === id && !item.summaryOnly)) {
            productsRef.current = [product, ...current.filter((item) => String(item.id) !== id)];
            setProducts(productsRef.current);
          }
          return productsRef.current.find((item) => String(item.id) === id) ?? product;
        })
        .finally(() => productRequests.current.delete(id));
      productRequests.current.set(id, request);
      return request;
    });
    return Promise.all(pending);
  }, [categoryNamesById]);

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
        loadInitialListingProducts(({ page, page_size }) =>
          catalogService.listProducts({ page, page_size }),
        ),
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
        setCategoryNamesById(Object.fromEntries(catMap));
      }

      if (brandRes.status === "fulfilled" && Array.isArray(brandRes.value)) {
        setBrands(brandRes.value.map((b) => b.name));
      }

      if (prodRes.status === "fulfilled") {
        const summaries = prodRes.value.map((product) => mapListingSummary(product, catMap));
        setProducts((current) => {
          const nextSummaries = summaries.filter((summary) =>
            !current.some((product) => String(product.id) === String(summary.id) && !product.summaryOnly),
          );
          return [
            ...nextSummaries,
            ...current.filter((product) => !nextSummaries.some((summary) => String(summary.id) === String(product.id))),
          ];
        });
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
        ensureProducts,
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
        categoryNamesById,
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
