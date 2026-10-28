import { useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router";
import {
  ArrowRight,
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
}: Props) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const [query, setQuery] = useState("");
  const location = useLocation();
  const submit = (event: FormEvent) => {
    event.preventDefault();
    onSearch(query);
    setMenuOpen(false);
  };
  return (
    <>
      <div className="topbar">
        <div className="container topbar-inner">
          <span>Miễn phí vận chuyển tiêu chuẩn từ 499K</span>
          <span>Mua sắm mới mẻ, mỗi ngày tại NAOH.</span>
          {/* <span>Demo giao diện E-commerce</span> */}
        </div>
      </div>
      <header className="site-header">
        <div className="container header-main">
          <button
            className="icon-button mobile-menu-btn"
            aria-label="Mở menu"
            onClick={() => setMenuOpen(true)}
          >
            <Menu size={23} />
          </button>
          <Link className="logo" to="/" aria-label="NAOH Shop trang chủ">
            NAOH<span className="logo-dot">.</span>
            <small>SHOP</small>
          </Link>
          <form className="search-box" onSubmit={submit}>
            <Search size={18} />
            <input
              aria-label="Tìm kiếm sản phẩm"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Tìm tên sản phẩm, thương hiệu..."
            />
            <button className="search-submit">
              Tìm kiếm <ArrowRight size={16} />
            </button>
          </form>
          <div className="header-actions">
            <div className="auth-header-account">
              <button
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
                <UserRound size={23} />
                <span>
                  {accountName
                    ? accountName.split(" ").slice(-1)[0]
                    : "Tài khoản"}
                </span>
              </button>
              {accountName && accountOpen && (
                <div className="auth-header-dropdown">
                  <strong>Xin chào, {accountName}</strong>
                  <span>
                    {isAdmin
                      ? "Vai trò: Quản trị viên"
                      : isSeller
                      ? "Vai trò: Người bán"
                      : "Vai trò: Khách hàng"}
                  </span>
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
                  {isCustomer && (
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
                      <Link
                        to="/seller/register"
                        onClick={() => setAccountOpen(false)}
                      >
                        Đăng ký mở gian hàng
                      </Link>
                    </>
                  )}
                  <button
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
              className="header-action counter"
              title="Sản phẩm yêu thích"
              onClick={onWishlist}
            >
              <Heart size={23} />
              {wishlistCount > 0 && <em>{wishlistCount}</em>}
              <span>Yêu thích</span>
            </button>
            <button
              className="header-action counter"
              title="Giỏ hàng"
              onClick={onOpenCart}
            >
              <ShoppingBag size={23} />
              {cartCount > 0 && <em>{cartCount}</em>}
              <span>Giỏ hàng</span>
            </button>
          </div>
        </div>
        <nav className="desktop-nav">
          <div className="container nav-inner">
            <div className="nav-links">
              <Link
                to="/"
                className={location.pathname === "/" ? "active" : ""}
              >
                Trang chủ
              </Link>
              <Link
                className={location.pathname === "/products" ? "active" : ""}
                to="/products"
              >
                Tất cả sản phẩm
              </Link>
              <Link to="/products?category=Âm thanh">Âm thanh</Link>
              <Link to="/products?category=Đồng hồ">Đồng hồ</Link>
              <Link to="/products?category=Laptop">Laptop</Link>
              <Link to="/promotions">Ưu đãi</Link>
              <Link to="/seller">Kênh người bán</Link>
              <Link to="/admin">Quản trị demo</Link>
            </div>
            <Link className="nav-right" to="/products">
              Khám phá ưu đãi <ArrowRight size={15} />
            </Link>
          </div>
        </nav>
      </header>
      {menuOpen && (
        <div className="overlay" onMouseDown={() => setMenuOpen(false)}>
          <aside
            className="mobile-drawer"
            onMouseDown={(e) => e.stopPropagation()}
          >
            <div className="drawer-top">
              <b>
                NAOH<span className="logo-dot">.</span> SHOP
              </b>
              <button
                className="icon-button"
                aria-label="Đóng"
                onClick={() => setMenuOpen(false)}
              >
                <X />
              </button>
            </div>
            <form onSubmit={submit} className="mobile-search">
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Tìm sản phẩm..."
              />
              <button>
                <Search size={19} />
              </button>
            </form>
            {[
              ["Trang chủ", "/"],
              ["Tất cả sản phẩm", "/products"],
              ["Giỏ hàng", "/cart"],
              ...(isAdmin
                ? [["Trang Quản trị", "/admin"]]
                : isSeller
                ? [["Kênh người bán", "/seller"]]
                : isCustomer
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
              <Link key={to} to={to} onClick={() => setMenuOpen(false)}>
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
