import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router";
import {
  ArrowRight,
  ChevronDown,
  Heart,
  Menu,
  Search,
  ShoppingBag,
  UserRound,
  X,
} from "lucide-react";

type Props = {
  cartCount: number;
  wishlistCount: number;
  onOpenCart: () => void;
  onSearch: (query: string) => void;
  onWishlist: () => void;
  onAccount: () => void;
  accountName?: string;
  isAdmin?: boolean;
  isSeller?: boolean;
  isCustomer?: boolean;
  onLogout?: () => void;
  categories?: string[];
};

export function Header({
  cartCount,
  wishlistCount,
  onOpenCart,
  onSearch,
  onWishlist,
  onAccount,
  accountName,
  isAdmin = false,
  isSeller = false,
  isCustomer = true,
  onLogout,
  categories = [],
}: Props) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const location = useLocation();
  const urlQuery = new URLSearchParams(location.search).get("q") ?? "";
  const activeCategory = new URLSearchParams(location.search).get("category") ?? "";
  const [query, setQuery] = useState(urlQuery);
  const accountMenuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setQuery(urlQuery);
  }, [urlQuery]);

  useEffect(() => {
    setAccountOpen(false);
    setMenuOpen(false);
  }, [location.pathname, location.search]);

  useEffect(() => {
    if (!accountOpen && !menuOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setAccountOpen(false);
        setMenuOpen(false);
      }
    };
    const onPointerDown = (event: MouseEvent) => {
      if (
        accountOpen &&
        accountMenuRef.current &&
        !accountMenuRef.current.contains(event.target as Node)
      ) {
        setAccountOpen(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("mousedown", onPointerDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("mousedown", onPointerDown);
    };
  }, [accountOpen, menuOpen]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    onSearch(query);
    setMenuOpen(false);
  };

  const quickCategories = categories.slice(0, 4);

  return (
    <>
      <div className="topbar">
        <div className="container topbar-inner">
          <span className="topbar-pill">
            <span className="topbar-dot" aria-hidden="true" />
            Miễn phí vận chuyển tiêu chuẩn cho đơn từ 499K
          </span>
          <span className="topbar-muted">
            Trợ lý AI mua sắm 24/7 · Đổi trả linh hoạt tại NAOH Shop
          </span>
        </div>
      </div>

      <header className="site-header">
        <div className="container header-main">
          <button
            type="button"
            className="icon-button mobile-menu-btn"
            aria-label="Mở menu"
            onClick={() => setMenuOpen(true)}
          >
            <Menu size={22} />
          </button>

          <Link className="logo" to="/" aria-label="NAOH Shop trang chủ">
            NAOH<span className="logo-dot">.</span>
            <small>SHOP</small>
          </Link>

          <form className="search-box" onSubmit={submit} role="search">
            <Search size={18} aria-hidden="true" />
            <input
              aria-label="Tìm kiếm sản phẩm hoặc cửa hàng"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Tìm sản phẩm, thương hiệu hoặc cửa hàng..."
            />
            {query && (
              <button
                type="button"
                className="search-clear"
                aria-label="Xóa từ khóa tìm kiếm"
                onClick={() => setQuery("")}
              >
                <X size={15} />
              </button>
            )}
            <button type="submit" className="search-submit">
              Tìm kiếm <ArrowRight size={15} />
            </button>
          </form>

          <div className="header-actions">
            <div className="auth-header-account" ref={accountMenuRef}>
              <button
                type="button"
                className="header-action"
                title={
                  accountName
                    ? `Xin chào, ${accountName}`
                    : "Đăng nhập / Đăng ký"
                }
                aria-expanded={accountName ? accountOpen : undefined}
                onClick={() =>
                  accountName ? setAccountOpen((open) => !open) : onAccount()
                }
              >
                <UserRound size={20} />
                <span>
                  {accountName
                    ? accountName.split(" ").slice(-1)[0]
                    : "Đăng nhập"}
                </span>
                {accountName && <ChevronDown size={14} aria-hidden="true" />}
              </button>
              {accountName && accountOpen && (
                <div className="auth-header-dropdown" role="menu">
                  <div className="auth-dropdown-head">
                    <strong>{accountName}</strong>
                    <span>
                      {isAdmin
                        ? "Quản trị viên"
                        : isSeller
                        ? "Người bán"
                        : "Khách hàng thành viên"}
                    </span>
                  </div>
                  <div className="auth-dropdown-links">
                    {isAdmin && (
                      <Link to="/admin" onClick={() => setAccountOpen(false)}>
                        Trang Quản trị viên
                      </Link>
                    )}
                    {isSeller && (
                      <Link to="/seller" onClick={() => setAccountOpen(false)}>
                        Seller Center
                      </Link>
                    )}
                    {(isCustomer || isSeller) && !isAdmin && (
                      <>
                        <Link to="/account" onClick={() => setAccountOpen(false)}>
                          Tài khoản của tôi
                        </Link>
                        <Link
                          to="/account/orders"
                          onClick={() => setAccountOpen(false)}
                        >
                          Đơn hàng
                        </Link>
                        <Link
                          to="/account/addresses"
                          onClick={() => setAccountOpen(false)}
                        >
                          Sổ địa chỉ
                        </Link>
                        {!isSeller && (
                          <Link
                            to="/seller/register"
                            onClick={() => setAccountOpen(false)}
                          >
                            Đăng ký mở gian hàng
                          </Link>
                        )}
                      </>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setAccountOpen(false);
                      onLogout?.();
                    }}
                  >
                    Đăng xuất
                  </button>
                </div>
              )}
            </div>

            <button
              type="button"
              className="header-action counter"
              title="Sản phẩm yêu thích"
              aria-label={`Sản phẩm yêu thích (${wishlistCount})`}
              onClick={onWishlist}
            >
              <Heart size={20} />
              {wishlistCount > 0 && <em>{wishlistCount}</em>}
              <span>Yêu thích</span>
            </button>

            <button
              type="button"
              className="header-action cart-trigger"
              title="Giỏ hàng"
              aria-label={`Mở giỏ hàng (${cartCount})`}
              onClick={onOpenCart}
            >
              <ShoppingBag size={19} />
              <span>Giỏ hàng</span>
              {cartCount > 0 && (
                <span className="header-action-badge">{cartCount}</span>
              )}
            </button>
          </div>
        </div>

        <nav className="desktop-nav" aria-label="Điều hướng chính">
          <div className="container nav-inner">
            <div className="nav-links">
              <Link
                to="/"
                className={location.pathname === "/" ? "active" : ""}
              >
                Trang chủ
              </Link>
              <Link
                className={
                  location.pathname === "/products" && !activeCategory
                    ? "active"
                    : ""
                }
                to="/products"
              >
                Tất cả sản phẩm
              </Link>
              <Link
                className={
                  location.pathname.startsWith("/shops") ? "active" : ""
                }
                to="/shops"
              >
                Cửa hàng
              </Link>
              {quickCategories.length > 0 && (
                <>
                  <span className="nav-divider" aria-hidden="true" />
                  {quickCategories.map((category) => (
                    <Link
                      key={category}
                      to={`/products?category=${encodeURIComponent(category)}`}
                      className={
                        location.pathname === "/products" &&
                        activeCategory === category
                          ? "active"
                          : ""
                      }
                    >
                      {category}
                    </Link>
                  ))}
                </>
              )}
            </div>
          </div>
        </nav>
      </header>

      {menuOpen && (
        <div className="overlay" onMouseDown={() => setMenuOpen(false)}>
          <aside
            className="mobile-drawer"
            onMouseDown={(e) => e.stopPropagation()}
            aria-label="Menu di động"
          >
            <div className="drawer-top">
              <span className="logo">
                NAOH<span className="logo-dot">.</span>
                <small>SHOP</small>
              </span>
              <button
                type="button"
                className="icon-button"
                aria-label="Đóng"
                onClick={() => setMenuOpen(false)}
              >
                <X size={21} />
              </button>
            </div>
            <form onSubmit={submit} className="mobile-search">
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                aria-label="Tìm kiếm sản phẩm hoặc cửa hàng"
                placeholder="Tìm sản phẩm, cửa hàng..."
              />
              <button type="submit" aria-label="Tìm kiếm">
                <Search size={18} />
              </button>
            </form>
            {[
              ["Trang chủ", "/"],
              ["Tất cả sản phẩm", "/products"],
              ["Cửa hàng", "/shops"],
              ["Giỏ hàng", "/cart"],
              ...(isAdmin
                ? [["Trang Quản trị", "/admin"]]
                : isSeller && accountName
                ? [
                    ["Kênh người bán", "/seller"],
                    ["Tài khoản", "/account"],
                    ["Đơn hàng", "/account/orders"],
                  ]
                : isCustomer && accountName
                ? [
                    ["Tài khoản", "/account"],
                    ["Đơn hàng", "/account/orders"],
                    ["Đăng ký bán hàng", "/seller/register"],
                  ]
                : [
                    ["Đăng nhập", "/auth/login"],
                    ["Đăng ký", "/auth/register"],
                  ]),
            ].map(([label, to]) => (
              <Link
                key={to}
                to={to}
                className={location.pathname === to ? "active" : ""}
                onClick={() => setMenuOpen(false)}
              >
                {label}
                <ArrowRight size={16} />
              </Link>
            ))}
            {accountName && (
              <button
                className="auth-mobile-logout"
                type="button"
                onClick={() => {
                  setMenuOpen(false);
                  onLogout?.();
                }}
              >
                Đăng xuất
              </button>
            )}
          </aside>
        </div>
      )}
    </>
  );
}
