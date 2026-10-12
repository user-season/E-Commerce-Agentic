import { useEffect, useState } from 'react';
import {
  ArrowLeft,
  BarChart3,
  Bell,
  Check,
  ChevronDown,
  Heart,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageCircle,
  Minus,
  Package,
  Plus,
  Search,
  Send,
  ShieldCheck,
  ShoppingBag,
  ShoppingCart,
  SlidersHorizontal,
  Star,
  Store,
  Trash2,
  User,
  X,
} from 'lucide-react';

import {
  commerceApi,
  getGuestToken,
  saveGuestToken,
  getSession,
  saveSession,
} from '../services/commerceApi';
import './marketplace.css';

const money = new Intl.NumberFormat('vi-VN', {
  style: 'currency',
  currency: 'VND',
  maximumFractionDigits: 0,
});
const LEGACY_GUEST_CART_KEY = 'commerce.guest-cart.v1';
const CATALOG_PAGE_SIZE = 12;

function viewFromPath() {
  return window.location.pathname.startsWith('/admin') ? 'admin' : 'shop';
}

function readGuestCart() {
  try {
    return JSON.parse(localStorage.getItem(LEGACY_GUEST_CART_KEY)) || [];
  } catch {
    return [];
  }
}

function writeGuestCart(items) {
  localStorage.setItem(LEGACY_GUEST_CART_KEY, JSON.stringify(items));
}

export default function MarketplaceApp() {
  const [session, setSession] = useState(getSession());
  const [view, setView] = useState(viewFromPath);
  const [facets, setFacets] = useState({ categories: [], brands: [] });
  const [catalog, setCatalog] = useState({ items: [], pagination: {} });
  const [filters, setFilters] = useState({
    q: '',
    category: '',
    brand: '',
    sort: 'newest',
  });
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [wishlistIds, setWishlistIds] = useState([]);
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [cart, setCart] = useState({ items: [], summary: {} });
  const [cartOpen, setCartOpen] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [checkoutOpen, setCheckoutOpen] = useState(false);
  const [chatId, setChatId] = useState(null);
  const [toast, setToast] = useState('');

  const user = session?.user;

  useEffect(() => {
    document.body.classList.add('commerce-body');
    const onSession = () => setSession(getSession());
    window.addEventListener('commerce-session', onSession);
    commerceApi
      .facets()
      .then(setFacets)
      .catch((error) => notify(error.message));
    return () => {
      document.body.classList.remove('commerce-body');
      window.removeEventListener('commerce-session', onSession);
    };
  }, []);

  useEffect(() => {
    const onPopState = () => setView(viewFromPath());
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    const timer = setTimeout(() => {
      commerceApi
        .products({ ...filters, page: 1, page_size: CATALOG_PAGE_SIZE })
        .then((result) => active && setCatalog(result))
        .catch((error) => notify(error.message))
        .finally(() => active && setLoading(false));
    }, 180);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [filters]);

  useEffect(() => {
    if (!session?.access_token) {
      setWishlistIds([]);
      return;
    }
    commerceApi
      .wishlist()
      .then((items) => setWishlistIds(items.map((item) => String(item.id))))
      .catch(() => setWishlistIds([]));
  }, [session?.access_token]);

  useEffect(() => {
    if (session?.access_token) refreshCart();
    else refreshGuestCart();
  }, [session?.access_token]);

  function notify(message) {
    setToast(message);
    window.clearTimeout(window.__commerceToast);
    window.__commerceToast = window.setTimeout(() => setToast(''), 3200);
  }

  async function refreshCart() {
    try {
      setCart(await commerceApi.cart());
    } catch (error) {
      notify(error.message);
    }
  }

  async function refreshGuestCart() {
    try {
      setCart(await commerceApi.guestCart());
    } catch (error) {
      notify(error.message);
    }
  }

  async function openProduct(id) {
    try {
      setSelectedProduct(await commerceApi.product(id));
    } catch (error) {
      notify(error.message);
    }
  }

  async function loadMoreProducts() {
    const currentPage = Number(catalog.pagination.page || 1);
    const totalPages = Number(catalog.pagination.pages || 1);
    if (loadingMore || currentPage >= totalPages) return;
    setLoadingMore(true);
    try {
      const result = await commerceApi.products({
        ...filters,
        page: currentPage + 1,
        page_size: CATALOG_PAGE_SIZE,
      });
      setCatalog((current) => ({
        ...result,
        items: [
          ...current.items,
          ...result.items.filter(
            (item) => !current.items.some((existing) => existing.id === item.id)
          ),
        ],
      }));
    } catch (error) {
      notify(error.message);
    } finally {
      setLoadingMore(false);
    }
  }

  async function toggleWishlist(productId) {
    if (!session) {
      notify('Vui lòng đăng nhập để thêm sản phẩm vào danh sách yêu thích');
      return;
    }
    const normalizedId = String(productId);
    const isSaved = wishlistIds.includes(normalizedId);
    try {
      if (isSaved) {
        await commerceApi.removeWishlist(productId);
        setWishlistIds((ids) => ids.filter((id) => id !== normalizedId));
        notify('Đã xóa khỏi danh sách yêu thích');
      } else {
        await commerceApi.addWishlist(productId);
        setWishlistIds((ids) => [...new Set([...ids, normalizedId])]);
        notify('Đã thêm vào danh sách yêu thích');
      }
    } catch (error) {
      notify(error.message);
    }
  }

  async function addToCart(product, variant, quantity = 1) {
    if (session) {
      try {
        setCart(
          await commerceApi.addCart({ variant_id: variant.id, quantity })
        );
        notify('Đã thêm sản phẩm vào giỏ hàng');
      } catch (error) {
        notify(error.message);
      }
      return;
    }
    try {
      setCart(
        await commerceApi.addGuestCart({ variant_id: variant.id, quantity })
      );
      notify('Đã lưu vào giỏ hàng tạm');
      return;
    } catch (error) {
      notify(error.message);
    }
    const items = readGuestCart();
    const existing = items.find((item) => item.variant_id === variant.id);
    if (existing)
      existing.quantity = Math.min(
        existing.quantity + quantity,
        variant.available_stock
      );
    else
      items.push({
        id: `guest-${variant.id}`,
        variant_id: variant.id,
        quantity,
        product_id: product.id,
        product_name: product.name,
        variant_name: variant.title,
        price: variant.price,
        compare_at_price: variant.compare_at_price,
        available_stock: variant.available_stock,
        image_url: selectedProduct?.images?.[0]?.url || '',
        store_name: product.store_name,
      });
    writeGuestCart(items);
    setCart({ items: [...items], summary: {} });
    notify('Đã lưu vào giỏ hàng tạm');
  }

  async function updateCartItem(item, quantity) {
    if (quantity < 1) return removeCartItem(item);
    if (session) {
      try {
        setCart(await commerceApi.updateCart(item.id, quantity));
      } catch (error) {
        notify(error.message);
      }
    } else {
      try {
        setCart(await commerceApi.updateGuestCart(item.id, quantity));
        return;
      } catch (error) {
        notify(error.message);
      }
      const items = readGuestCart().map((row) =>
        row.id === item.id ? { ...row, quantity } : row
      );
      writeGuestCart(items);
      setCart({ items, summary: {} });
    }
  }

  async function removeCartItem(item) {
    if (session) {
      try {
        await commerceApi.removeCart(item.id);
        await refreshCart();
      } catch (error) {
        notify(error.message);
      }
    } else {
      try {
        await commerceApi.removeGuestCart(item.id);
        await refreshGuestCart();
        return;
      } catch (error) {
        notify(error.message);
      }
      const items = readGuestCart().filter((row) => row.id !== item.id);
      writeGuestCart(items);
      setCart({ items, summary: {} });
    }
  }

  async function onAuthenticated(result) {
    saveSession(result);
    setSession(result);
    setAuthOpen(false);
    const guestToken = getGuestToken();
    if (guestToken) {
      try {
        setCart(await commerceApi.mergeGuestCart(guestToken));
      } catch {
        /* stock may have changed */
      }
      saveGuestToken('');
      await refreshCart();
      notify(`Xin chÃ o ${result.user.full_name}`);
      return;
    }
    const guestItems = readGuestCart();
    for (const item of guestItems) {
      try {
        await commerceApi.addCart({
          variant_id: item.variant_id,
          quantity: item.quantity,
        });
      } catch {
        /* stock may have changed */
      }
    }
    writeGuestCart([]);
    await refreshCart();
    notify(`Xin chào ${result.user.full_name}`);
  }

  const cartCount = cart.items.reduce(
    (sum, item) => sum + Number(item.quantity),
    0
  );
  const cartSubtotal = cart.items.reduce(
    (sum, item) => sum + Number(item.price) * Number(item.quantity),
    0
  );

  function navigate(nextView) {
    setView(nextView);
    const nextPath = nextView === 'admin' ? '/admin' : '/';
    if (window.location.pathname !== nextPath) {
      window.history.pushState({}, '', nextPath);
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  return (
    <div className="marketplace">
      <CommerceHeader
        user={user}
        cartCount={cartCount}
        filters={filters}
        setFilters={setFilters}
        onShop={() => navigate('shop')}
        onCart={() => setCartOpen(true)}
        onAuth={() => setAuthOpen(true)}
        onAccount={() => navigate('account')}
        onSeller={() => navigate('seller')}
        onAdmin={() => navigate('admin')}
        onLogout={async () => {
          try {
            if (session?.refresh_token)
              await commerceApi.logout(session.refresh_token);
          } catch {}
          saveSession(null);
          setSession(null);
          navigate('shop');
        }}
      />

      {view === 'shop' && (
        <CatalogView
          facets={facets}
          catalog={catalog}
          filters={filters}
          setFilters={setFilters}
          loading={loading}
          loadingMore={loadingMore}
          onProduct={openProduct}
          onLoadMore={loadMoreProducts}
          wishlistIds={wishlistIds}
          onWishlist={toggleWishlist}
        />
      )}
      {view === 'account' &&
        (user ? (
          <AccountView
            user={user}
            onBack={() => navigate('shop')}
            notify={notify}
            onWishlist={toggleWishlist}
          />
        ) : (
          <SignInPrompt
            onAuth={() => setAuthOpen(true)}
            onBack={() => navigate('shop')}
          />
        ))}
      {view === 'seller' &&
        (user?.role === 'seller' ? (
          <SellerCenter
            facets={facets}
            notify={notify}
            onBack={() => navigate('shop')}
          />
        ) : (
          <RolePrompt
            title="Kênh người bán"
            message="Đăng nhập bằng tài khoản người bán để quản lý gian hàng, tồn kho và đơn hàng."
            onAuth={() => setAuthOpen(true)}
            onBack={() => navigate('shop')}
          />
        ))}
      {view === 'admin' &&
        (user?.role === 'admin' ? (
          <AdminConsole notify={notify} onBack={() => navigate('shop')} />
        ) : (
          <RolePrompt
            title="Trung tâm quản trị"
            message="Khu vực này chỉ dành cho quản trị viên hệ thống."
            onAuth={() => setAuthOpen(true)}
            onBack={() => navigate('shop')}
          />
        ))}

      {selectedProduct && (
        <ProductDialog
          data={selectedProduct}
          onClose={() => setSelectedProduct(null)}
          onAdd={addToCart}
          notify={notify}
          session={session}
          isWishlisted={wishlistIds.includes(
            String(selectedProduct.product.id)
          )}
          onWishlist={() => toggleWishlist(selectedProduct.product.id)}
          onChat={async () => {
            if (!session) {
              setAuthOpen(true);
              return;
            }
            try {
              const conversation = await commerceApi.openConversation(
                selectedProduct.product.store_slug
              );
              setChatId((current) =>
                current === conversation.public_id ? null : conversation.public_id
              );
            } catch (error) {
              notify(error.message);
            }
          }}
        />
      )}
      {authOpen && (
        <AuthDialog
          onClose={() => setAuthOpen(false)}
          onAuthenticated={onAuthenticated}
        />
      )}
      {cartOpen && (
        <CartDrawer
          items={cart.items}
          subtotal={cartSubtotal}
          onClose={() => setCartOpen(false)}
          onUpdate={updateCartItem}
          onRemove={removeCartItem}
          onCheckout={() => {
            setCartOpen(false);
            setCheckoutOpen(true);
          }}
        />
      )}
      {checkoutOpen && (
        <CheckoutDialog
          session={session}
          items={cart.items}
          subtotal={cartSubtotal}
          onClose={() => setCheckoutOpen(false)}
          onAuth={() => {
            setCheckoutOpen(false);
            setAuthOpen(true);
          }}
          onComplete={() => {
            writeGuestCart([]);
            setCart({ items: [], summary: {} });
            setCheckoutOpen(false);
            notify('Đặt hàng thành công');
            if (session) navigate('account');
          }}
        />
      )}
      {chatId && (
        <ChatDialog
          conversationId={chatId}
          user={user}
          onClose={() => setChatId(null)}
          notify={notify}
        />
      )}
      {['customer', 'seller'].includes(user?.role) && (
        <CommerceAssistant
          role={user.role === 'seller' ? 'seller' : 'customer'}
          notify={notify}
          onChanged={() => window.dispatchEvent(new Event('commerce:data-changed'))}
        />
      )}
      {toast && (
        <div className="commerce-toast" role="status">
          {toast.toLowerCase().includes('đăng nhập') ? (
            <User size={16} />
          ) : (
            <Check size={16} />
          )}
          {toast}
        </div>
      )}
    </div>
  );
}

function CommerceHeader({
  user,
  cartCount,
  filters,
  setFilters,
  onShop,
  onCart,
  onAuth,
  onAccount,
  onSeller,
  onAdmin,
  onLogout,
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  return (
    <>
      <div className="utility-bar">
        <span>Miễn phí vận chuyển cho đơn từ 1.000.000đ</span>
        <a href="/ops">Trung tâm vận hành</a>
      </div>
      <header className="commerce-header">
        <button
          className="brand"
          onClick={onShop}
          aria-label="Nova Market - Trang mua sắm"
        >
          <span className="brand-mark">N</span>
          <span>
            Nova Market<small>Mua sắm có chọn lọc</small>
          </span>
        </button>
        <div className="header-search">
          <Search size={18} />
          <input
            value={filters.q}
            onChange={(event) =>
              setFilters((current) => ({ ...current, q: event.target.value }))
            }
            placeholder="Tìm sản phẩm, thương hiệu..."
            aria-label="Tìm kiếm sản phẩm"
          />
        </div>
        <nav className="header-actions">
          <button
            className="icon-command"
            onClick={onSeller}
            title="Kênh người bán"
          >
            <Store />
            <span>Kênh bán</span>
          </button>
          {user?.role === 'admin' && (
            <button className="icon-command" onClick={onAdmin} title="Quản trị">
              <ShieldCheck />
              <span>Quản trị</span>
            </button>
          )}
          <button
            className="icon-command cart-command"
            onClick={onCart}
            title="Giỏ hàng"
          >
            <ShoppingCart />
            <span>Giỏ hàng</span>
            {cartCount > 0 && <b>{cartCount}</b>}
          </button>
          <div className="account-menu">
            <button
              className="icon-command"
              onClick={() => (user ? setMenuOpen(!menuOpen) : onAuth())}
            >
              <User />
              <span>
                {user ? (
                  <>
                    {user.full_name.split(' ').slice(-1)}{' '}
                    <ChevronDown size={14} />
                  </>
                ) : (
                  'Đăng nhập'
                )}
              </span>
              {/* <ChevronDown size={14} /> */}
            </button>
            {menuOpen && user && (
              <div className="account-popover">
                <div>
                  <strong>{user.full_name}</strong>
                  <small>{user.email}</small>
                </div>
                <button
                  onClick={() => {
                    setMenuOpen(false);
                    onAccount();
                  }}
                >
                  <Package size={16} />
                  Tài khoản & đơn hàng
                </button>
                {user.role === 'seller' && (
                  <button
                    onClick={() => {
                      setMenuOpen(false);
                      onSeller();
                    }}
                  >
                    <Store size={16} />
                    Seller Center
                  </button>
                )}
                {user.role === 'admin' && (
                  <button
                    onClick={() => {
                      setMenuOpen(false);
                      onAdmin();
                    }}
                  >
                    <ShieldCheck size={16} />
                    Admin Console
                  </button>
                )}
                <button onClick={onLogout}>
                  <LogOut size={16} />
                  Đăng xuất
                </button>
              </div>
            )}
          </div>
        </nav>
      </header>
    </>
  );
}

function CatalogView({
  facets,
  catalog,
  filters,
  setFilters,
  loading,
  loadingMore,
  onProduct,
  onLoadMore,
  wishlistIds,
  onWishlist,
}) {
  const hasMore =
    Number(catalog.pagination.page || 1) <
    Number(catalog.pagination.pages || 1);
  return (
    <main className="shop-layout">
      <aside className="catalog-filters">
        <div className="filter-heading">
          <SlidersHorizontal size={17} />
          <strong>Bộ lọc</strong>
        </div>
        <label>
          Danh mục
          <select
            value={filters.category}
            onChange={(event) =>
              setFilters((f) => ({ ...f, category: event.target.value }))
            }
          >
            <option value="">Tất cả danh mục</option>
            {facets.categories.map((item) => (
              <option key={item.id} value={item.slug}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Thương hiệu
          <select
            value={filters.brand}
            onChange={(event) =>
              setFilters((f) => ({ ...f, brand: event.target.value }))
            }
          >
            <option value="">Tất cả thương hiệu</option>
            {facets.brands.map((item) => (
              <option key={item.id} value={item.slug}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <button
          className="text-button"
          onClick={() =>
            setFilters({ q: '', category: '', brand: '', sort: 'newest' })
          }
        >
          Xóa bộ lọc
        </button>
        <div className="buyer-assurance">
          <ShieldCheck size={20} />
          <div>
            <strong>Mua sắm an tâm</strong>
            <span>Đổi trả minh bạch và thanh toán được bảo vệ.</span>
          </div>
        </div>
      </aside>
      <section className="catalog-content">
        <div className="catalog-toolbar">
          <div>
            <p className="eyebrow">Sản phẩm tuyển chọn</p>
            <h1>
              {filters.category
                ? facets.categories.find((x) => x.slug === filters.category)
                    ?.name
                : 'Khám phá hôm nay'}
            </h1>
            {/* <span>{catalog.pagination.total || 0} sản phẩm phù hợp</span> */}
          </div>
          <label>
            Sắp xếp
            <select
              value={filters.sort}
              onChange={(event) =>
                setFilters((f) => ({ ...f, sort: event.target.value }))
              }
            >
              <option value="newest">Mới nhất</option>
              <option value="popular">Bán chạy</option>
              <option value="rating">Đánh giá cao</option>
              <option value="price_asc">Giá thấp đến cao</option>
              <option value="price_desc">Giá cao đến thấp</option>
            </select>
          </label>
        </div>
        {loading ? (
          <ProductSkeleton />
        ) : catalog.items.length ? (
          <div className="product-grid">
            {catalog.items.map((product) => (
              <ProductCard
                key={product.id}
                product={product}
                onOpen={() => onProduct(product.id)}
                isWishlisted={wishlistIds.includes(String(product.id))}
                onWishlist={() => onWishlist(product.id)}
              />
            ))}
          </div>
        ) : (
          <EmptyState
            title="Không tìm thấy sản phẩm"
            message="Thử thay đổi từ khóa hoặc bộ lọc để xem thêm kết quả."
          />
        )}
        {!loading && hasMore && (
          <div className="load-more-row">
            <button
              className="secondary-button"
              onClick={onLoadMore}
              disabled={loadingMore}
            >
              <Plus size={17} />
              {loadingMore ? 'Đang tải...' : 'Tải thêm sản phẩm'}
            </button>
            {/* <span>
              Đã hiển thị {catalog.items.length}/{catalog.pagination.total} sản
              phẩm
            </span> */}
          </div>
        )}
      </section>
    </main>
  );
}

function ProductCard({ product, onOpen, isWishlisted = false, onWishlist }) {
  const discount =
    product.compare_at_price > product.min_price
      ? Math.round((1 - product.min_price / product.compare_at_price) * 100)
      : 0;
  return (
    <article className="product-card" onClick={onOpen}>
      <div className="product-image-wrap">
        <img src={product.image_url} alt={product.name} loading="lazy" />
        {discount > 0 && <span className="discount-badge">-{discount}%</span>}
        <button
          className={`heart-button ${isWishlisted ? 'active' : ''}`}
          title={isWishlisted ? 'Bỏ khỏi yêu thích' : 'Thêm vào yêu thích'}
          aria-pressed={isWishlisted}
          onClick={(event) => {
            event.stopPropagation();
            onWishlist?.();
          }}
        >
          <Heart size={18} fill={isWishlisted ? 'currentColor' : 'none'} />
        </button>
      </div>
      <div className="product-copy">
        <span className="product-brand">
          {product.brand_name || product.store_name}
        </span>
        <h2>{product.name}</h2>
        <div className="rating">
          <span>★ {Number(product.rating_avg).toFixed(1)}</span>
          <small>Đã bán {product.sold_count}</small>
        </div>
        <div className="price">
          <strong>{money.format(product.min_price)}</strong>
          {product.compare_at_price && (
            <del>{money.format(product.compare_at_price)}</del>
          )}
        </div>
      </div>
    </article>
  );
}

function ProductDialog({
  data,
  onClose,
  onAdd,
  isWishlisted,
  onWishlist,
  onChat,
}) {
  const { product, variants, images, reviews } = data;
  const [variant, setVariant] = useState(variants[0]);
  const [quantity, setQuantity] = useState(1);
  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <section
        className="product-dialog"
        role="dialog"
        aria-modal="true"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <button className="modal-close" onClick={onClose} title="Đóng">
          <X />
        </button>
        <div className="product-gallery">
          <img src={images[0]?.url} alt={product.name} />
          {images.length > 1 && (
            <div className="thumbnail-row">
              {images.map((image) => (
                <img key={image.url} src={image.url} alt={image.alt_text} />
              ))}
            </div>
          )}
        </div>
        <div className="product-detail">
          <p className="eyebrow">
            {product.brand_name || product.category_name}
          </p>
          <h2>{product.name}</h2>
          <div className="detail-rating">
            <strong>★ {Number(product.rating_avg).toFixed(1)}</strong>
            <span>{product.rating_count} đánh giá</span>
            <span>{product.sold_count} đã bán</span>
          </div>
          <p className="detail-description">{product.description}</p>
          <div className="variant-picker">
            <label>Phân loại</label>
            <div>
              {variants.map((item) => (
                <button
                  className={variant?.id === item.id ? 'selected' : ''}
                  key={item.id}
                  onClick={() => {
                    setVariant(item);
                    setQuantity(1);
                  }}
                >
                  {item.title}
                </button>
              ))}
            </div>
          </div>
          <div className="detail-price">
            <strong>{money.format(variant?.price || 0)}</strong>
            {variant?.compare_at_price && (
              <del>{money.format(variant.compare_at_price)}</del>
            )}
          </div>
          <div className="stock-line">
            <span>Còn {variant?.available_stock || 0} sản phẩm</span>
            <div className="quantity-stepper">
              <button onClick={() => setQuantity(Math.max(1, quantity - 1))}>
                <Minus />
              </button>
              <span>{quantity}</span>
              <button
                onClick={() =>
                  setQuantity(Math.min(variant.available_stock, quantity + 1))
                }
              >
                <Plus />
              </button>
            </div>
          </div>
          <div className="detail-actions">
            <button
              className={`secondary-button ${isWishlisted ? 'wishlist-active' : ''}`}
              onClick={onWishlist}
              aria-pressed={isWishlisted}
            >
              <Heart size={18} fill={isWishlisted ? 'currentColor' : 'none'} />
              {isWishlisted ? 'Đã yêu thích' : 'Yêu thích'}
            </button>
            <button
              className="primary-button"
              disabled={!variant?.available_stock}
              onClick={() => onAdd(product, variant, quantity)}
            >
              <ShoppingCart size={18} />
              Thêm vào giỏ
            </button>
          </div>
          <div className="store-strip">
            <Store size={20} />
            <div>
              <strong>{product.store_name}</strong>
              <span>Gian hàng được kiểm duyệt</span>
            </div>
            <button onClick={onChat}>Chat</button>
          </div>
          {reviews.length > 0 && (
            <div className="review-preview">
              <strong>Đánh giá gần đây</strong>
              <p>
                “{reviews[0].content || reviews[0].title || 'Sản phẩm tốt.'}”
              </p>
              <span>{reviews[0].reviewer_name}</span>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

function AuthDialog({ onClose, onAuthenticated }) {
  const [mode, setMode] = useState('login');
  const [role, setRole] = useState('customer');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const form = Object.fromEntries(new FormData(event.currentTarget));
    try {
      console.log(`Email: ${form.email}`);
      console.log(`password: ${form.password}`);
      const result =
        mode === 'login'
          ? await commerceApi.login({
              email: form.email,
              password: form.password,
            })
          : await commerceApi.register({
              email: form.email,
              password: form.password,
              full_name: form.full_name,
              phone: form.phone || null,
              role,
              store_name: role === 'seller' ? form.store_name : null,
            });
      await onAuthenticated(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <section
        className="auth-dialog"
        role="dialog"
        aria-modal="true"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <button className="modal-close" onClick={onClose}>
          <X />
        </button>
        <div className="auth-intro">
          <span className="brand-mark">N</span>
          <h2>
            {mode === 'login' ? 'Chào mừng trở lại' : 'Tạo tài khoản Nova'}
          </h2>
          <p>
            {mode === 'login'
              ? 'Đăng nhập để đồng bộ giỏ hàng và theo dõi đơn.'
              : 'Mua sắm hoặc bắt đầu xây dựng gian hàng của bạn.'}
          </p>
        </div>
        {mode === 'register' && (
          <div className="segmented">
            <button
              className={role === 'customer' ? 'active' : ''}
              onClick={() => setRole('customer')}
            >
              Khách hàng
            </button>
            <button
              className={role === 'seller' ? 'active' : ''}
              onClick={() => setRole('seller')}
            >
              Người bán
            </button>
          </div>
        )}
        <form onSubmit={submit} className="form-stack">
          {mode === 'register' && (
            <>
              <label>
                Họ và tên
                <input name="full_name" required minLength="2" />
              </label>
              <label>
                Số điện thoại
                <input name="phone" />
              </label>
              {role === 'seller' && (
                <label>
                  Tên gian hàng
                  <input name="store_name" required minLength="2" />
                </label>
              )}
            </>
          )}
          <label>
            Email
            <input name="email" type="email" required />
          </label>
          <label>
            Mật khẩu
            <input name="password" type="password" required minLength="8" />
          </label>
          {error && <p className="form-error">{error}</p>}
          <button className="primary-button full" disabled={busy}>
            {busy
              ? 'Đang xử lý...'
              : mode === 'login'
                ? 'Đăng nhập'
                : 'Đăng ký'}
          </button>
        </form>
        <p className="auth-switch">
          {mode === 'login' ? 'Chưa có tài khoản?' : 'Đã có tài khoản?'}{' '}
          <button
            onClick={() => {
              setMode(mode === 'login' ? 'register' : 'login');
              setError('');
            }}
          >
            {mode === 'login' ? 'Đăng ký' : 'Đăng nhập'}
          </button>
        </p>
      </section>
    </div>
  );
}

function CartDrawer({
  items,
  subtotal,
  onClose,
  onUpdate,
  onRemove,
  onCheckout,
}) {
  return (
    <div className="drawer-backdrop" onMouseDown={onClose}>
      <aside
        className="cart-drawer"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="drawer-heading">
          <div>
            <ShoppingCart />
            <h2>Giỏ hàng</h2>
            <span>{items.length} sản phẩm</span>
          </div>
          <button onClick={onClose}>
            <X />
          </button>
        </div>
        <div className="cart-items">
          {items.length ? (
            items.map((item) => (
              <div className="cart-item" key={item.id}>
                <img src={item.image_url} alt={item.product_name} />
                <div>
                  <strong>{item.product_name}</strong>
                  <span>{item.variant_name}</span>
                  <b>{money.format(item.price)}</b>
                  <div className="cart-row">
                    <div className="quantity-stepper">
                      <button onClick={() => onUpdate(item, item.quantity - 1)}>
                        <Minus />
                      </button>
                      <span>{item.quantity}</span>
                      <button
                        disabled={item.quantity >= item.available_stock}
                        onClick={() => onUpdate(item, item.quantity + 1)}
                      >
                        <Plus />
                      </button>
                    </div>
                    <button
                      className="delete-button"
                      onClick={() => onRemove(item)}
                      title="Xóa"
                    >
                      <Trash2 />
                    </button>
                  </div>
                </div>
              </div>
            ))
          ) : (
            <EmptyState
              title="Giỏ hàng đang trống"
              message="Thêm sản phẩm bạn yêu thích để bắt đầu."
            />
          )}
        </div>
        {items.length > 0 && (
          <div className="cart-summary">
            <div>
              <span>Tạm tính</span>
              <strong>{money.format(subtotal)}</strong>
            </div>
            <p>Phí vận chuyển và ưu đãi được tính ở bước tiếp theo.</p>
            <button className="primary-button full" onClick={onCheckout}>
              Tiến hành thanh toán
            </button>
          </div>
        )}
      </aside>
    </div>
  );
}

function ChatDialog({ conversationId, user, onClose, notify }) {
  const [messages, setMessages] = useState([]);

  async function load() {
    try {
      setMessages(await commerceApi.conversationMessages(conversationId));
    } catch (error) {
      notify(error.message);
    }
  }

  useEffect(() => {
    load();
  }, [conversationId]);

  async function submit(event) {
    event.preventDefault();
    const input = event.currentTarget.elements.message;
    const content = input.value.trim();
    if (!content) return;
    try {
      await commerceApi.sendMessage(conversationId, content);
      input.value = '';
      await load();
    } catch (error) {
      notify(error.message);
    }
  }

  return (
    <div className="drawer-backdrop" onMouseDown={onClose}>
      <aside
        className="chat-drawer"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="drawer-heading">
          <div>
            <Store />
            <h2>Chat với người bán</h2>
          </div>
          <button onClick={onClose}>
            <X />
          </button>
        </div>
        <div className="chat-messages">
          {messages.map((message) => (
            <div
              className={
                String(message.sender_id) === String(user.id) ? 'mine' : ''
              }
              key={message.id}
            >
              <strong>{message.sender_name}</strong>
              <p>{message.content}</p>
              <small>
                {new Date(message.created_at).toLocaleTimeString('vi-VN')}
              </small>
            </div>
          ))}
          {!messages.length && (
            <EmptyState
              title="Bắt đầu cuộc trò chuyện"
              message="Hỏi người bán về sản phẩm, tồn kho hoặc chính sách giao hàng."
            />
          )}
        </div>
        <form className="chat-compose" onSubmit={submit}>
          <input
            name="message"
            placeholder="Nhập tin nhắn..."
            autoComplete="off"
          />
          <button className="primary-button">Gửi</button>
        </form>
      </aside>
    </div>
  );
}

function CheckoutDialog({
  session,
  items,
  subtotal,
  onClose,
  onAuth,
  onComplete,
}) {
  const [addresses, setAddresses] = useState([]);
  const [selectedAddress, setSelectedAddress] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    if (session)
      commerceApi
        .addresses()
        .then((rows) => {
          setAddresses(rows);
          setSelectedAddress(
            String(rows.find((x) => x.is_default)?.id || rows[0]?.id || '')
          );
        })
        .catch((err) => setError(err.message));
  }, [session]);
  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const data = Object.fromEntries(new FormData(event.currentTarget));
    try {
      if (session) {
        let addressId = Number(selectedAddress);
        if (!addressId) {
          const address = await commerceApi.createAddress({
            label: 'Nhà riêng',
            receiver_name: data.receiver_name,
            phone: data.phone,
            address_line: data.address_line,
            ward: data.ward || null,
            district: data.district || null,
            city: data.city,
            postal_code: null,
            is_default: true,
          });
          addressId = address.id;
        }
        await commerceApi.checkout({
          address_id: addressId,
          payment_method: data.payment_method,
          shipping_method: data.shipping_method,
          voucher_code: data.voucher_code || null,
          customer_note: data.customer_note || '',
          idempotency_key: crypto.randomUUID
            ? crypto.randomUUID()
            : `${Date.now()}-${Math.random()}`,
        });
      } else {
        await commerceApi.guestCheckout({
          email: data.email,
          address: {
            label: 'Giao hàng',
            receiver_name: data.receiver_name,
            phone: data.phone,
            address_line: data.address_line,
            ward: data.ward || null,
            district: data.district || null,
            city: data.city,
            postal_code: null,
            is_default: false,
          },
          items: items.map((item) => ({
            variant_id: item.variant_id,
            quantity: item.quantity,
          })),
          payment_method: data.payment_method,
          shipping_method: data.shipping_method,
          customer_note: data.customer_note || '',
        });
      }
      onComplete();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <section
        className="checkout-dialog"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <button className="modal-close" onClick={onClose}>
          <X />
        </button>
        <div className="checkout-heading">
          <span>Thanh toán an toàn</span>
          <h2>Xác nhận đơn hàng</h2>
          <p>
            {items.length} sản phẩm · {money.format(subtotal)}
          </p>
        </div>
        <form onSubmit={submit} className="checkout-grid">
          <div className="checkout-fields">
            {!session && (
              <label>
                Email nhận xác nhận
                <input name="email" type="email" required />
              </label>
            )}
            {session && addresses.length > 0 && (
              <label>
                Địa chỉ đã lưu
                <select
                  value={selectedAddress}
                  onChange={(event) => setSelectedAddress(event.target.value)}
                >
                  <option value="">Thêm địa chỉ mới</option>
                  {addresses.map((address) => (
                    <option key={address.id} value={address.id}>
                      {address.label} · {address.address_line}, {address.city}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {(!session || !selectedAddress) && (
              <>
                <label>
                  Người nhận
                  <input name="receiver_name" required />
                </label>
                <label>
                  Số điện thoại
                  <input name="phone" required minLength="8" />
                </label>
                <label className="wide">
                  Địa chỉ
                  <input name="address_line" required />
                </label>
                <label>
                  Phường/Xã
                  <input name="ward" />
                </label>
                <label>
                  Quận/Huyện
                  <input name="district" />
                </label>
                <label>
                  Thành phố/Tỉnh
                  <input name="city" required />
                </label>
              </>
            )}
            <label>
              Vận chuyển
              <select name="shipping_method" defaultValue="standard">
                <option value="economy">Tiết kiệm · 4-6 ngày</option>
                <option value="standard">Tiêu chuẩn · 2-4 ngày</option>
                <option value="express">Hỏa tốc · 1-2 ngày</option>
              </select>
            </label>
            <label>
              Thanh toán
              <select name="payment_method" defaultValue="cod">
                <option value="cod">Thanh toán khi nhận hàng</option>
                <option value="bank_card">Thẻ ngân hàng</option>
                <option value="e_wallet">Ví điện tử</option>
                <option value="bank_transfer">Chuyển khoản</option>
              </select>
            </label>
            {session && (
              <label>
                Mã giảm giá
                <input name="voucher_code" />
              </label>
            )}
            <label className="wide">
              Ghi chú
              <input name="customer_note" />
            </label>
          </div>
          <aside className="checkout-summary">
            <strong>Tóm tắt</strong>
            <div>
              <span>Tạm tính</span>
              <b>{money.format(subtotal)}</b>
            </div>
            <div>
              <span>Phí vận chuyển</span>
              <b>Tính theo gian hàng</b>
            </div>
            <hr />
            <p>
              Đơn thanh toán online sẽ ở trạng thái chờ cho đến khi cổng thanh
              toán xác nhận.
            </p>
            {error && <p className="form-error">{error}</p>}
            <button className="primary-button full" disabled={busy}>
              {busy ? 'Đang tạo đơn...' : 'Đặt hàng'}
            </button>
            {!session && (
              <button type="button" className="text-button" onClick={onAuth}>
                Đăng nhập để tích điểm
              </button>
            )}
          </aside>
        </form>
      </section>
    </div>
  );
}

function AccountView({ user, onBack, notify, onWishlist }) {
  const [tab, setTab] = useState('orders');
  const [orders, setOrders] = useState([]);
  const [wishlist, setWishlist] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [reviewOrder, setReviewOrder] = useState(null);
  async function loadOrders() {
    try {
      setOrders(await commerceApi.orders());
    } catch (error) {
      notify(error.message);
    }
  }
  useEffect(() => {
    loadOrders();
    commerceApi
      .wishlist()
      .then(setWishlist)
      .catch(() => {});
    commerceApi
      .notifications()
      .then(setNotifications)
      .catch(() => {});
    window.addEventListener('commerce:data-changed', loadOrders);
    return () => window.removeEventListener('commerce:data-changed', loadOrders);
  }, []);
  async function openReviews(orderId) {
    try {
      setReviewOrder(await commerceApi.order(orderId));
    } catch (error) {
      notify(error.message);
    }
  }
  return (
    <>
      <Workspace
        title="Tài khoản của tôi"
        subtitle={user.email}
        onBack={onBack}
        tabs={[
          ['orders', 'Đơn hàng'],
          ['wishlist', 'Yêu thích'],
          ['notifications', 'Thông báo'],
          ['profile', 'Hồ sơ'],
        ]}
        active={tab}
        onTab={setTab}
      >
        {tab === 'orders' && (
          <div className="order-list">
            {orders.length ? (
              orders.map((order) => (
                <article className="order-row" key={order.id}>
                  <img src={order.image_url} alt="" />
                  <div>
                    <small>{order.order_number}</small>
                    <strong>{order.store_name}</strong>
                    <span>
                      {order.item_count} sản phẩm ·{' '}
                      {new Date(order.placed_at).toLocaleDateString('vi-VN')}
                    </span>
                  </div>
                  <div>
                    <StatusBadge value={order.status} />
                    <b>{money.format(order.total_amount)}</b>
                    {['pending_confirmation', 'confirmed'].includes(
                      order.status
                    ) && (
                      <button
                        onClick={async () => {
                          try {
                            await commerceApi.cancelOrder(order.id);
                            setOrders(await commerceApi.orders());
                          } catch (e) {
                            notify(e.message);
                          }
                        }}
                      >
                        Hủy đơn
                      </button>
                    )}
                    {order.status === 'delivered' && (
                      <button
                        className="review-order-button"
                        onClick={() => openReviews(order.id)}
                      >
                        <Star size={13} />
                        Đánh giá sản phẩm
                      </button>
                    )}
                  </div>
                </article>
              ))
            ) : (
              <EmptyState
                title="Chưa có đơn hàng"
                message="Đơn hàng mới sẽ xuất hiện tại đây."
              />
            )}
          </div>
        )}
        {tab === 'wishlist' && (
          <div className="product-grid compact">
            {wishlist.map((product) => (
              <ProductCard
                key={product.id}
                product={{
                  ...product,
                  store_name: 'Đã lưu',
                  sold_count: 0,
                  rating_count: 0,
                }}
                onOpen={() => {}}
                isWishlisted
                onWishlist={async () => {
                  await onWishlist(product.id);
                  setWishlist((items) =>
                    items.filter((item) => item.id !== product.id)
                  );
                }}
              />
            ))}
            {!wishlist.length && (
              <EmptyState
                title="Chưa có sản phẩm yêu thích"
                message="Nhấn biểu tượng trái tim để lưu lại sản phẩm."
              />
            )}
          </div>
        )}
        {tab === 'notifications' && (
          <div className="notification-list">
            {notifications.map((item) => (
              <div key={item.id}>
                <Bell size={18} />
                <div>
                  <strong>{item.title}</strong>
                  <p>{item.body}</p>
                  <small>
                    {new Date(item.created_at).toLocaleString('vi-VN')}
                  </small>
                </div>
              </div>
            ))}
            {!notifications.length && (
              <EmptyState
                title="Không có thông báo mới"
                message="Cập nhật đơn hàng và ưu đãi sẽ xuất hiện tại đây."
              />
            )}
          </div>
        )}
        {tab === 'profile' && <ProfilePane user={user} notify={notify} />}
      </Workspace>
      {reviewOrder && (
        <ReviewDialog
          detail={reviewOrder}
          onClose={() => setReviewOrder(null)}
          notify={notify}
          onReviewed={async () => {
            const refreshed = await commerceApi.order(
              reviewOrder.order.public_order_id
            );
            setReviewOrder(refreshed);
            return refreshed;
          }}
        />
      )}
    </>
  );
}

function ReviewDialog({ detail, onClose, notify, onReviewed }) {
  const reviewableItems = detail.items.filter((item) => !item.reviewed);
  const [selectedId, setSelectedId] = useState(reviewableItems[0]?.id || null);
  const [rating, setRating] = useState(5);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const selectedItem = detail.items.find((item) => item.id === selectedId);

  async function submit(event) {
    event.preventDefault();
    if (!selectedItem) return;
    setBusy(true);
    setError('');
    const form = Object.fromEntries(new FormData(event.currentTarget));
    try {
      await commerceApi.createReview(selectedItem.product_public_id, {
        order_item_id: selectedItem.id,
        rating,
        title: form.title || '',
        content: form.content || '',
        media_urls: form.media_url ? [form.media_url] : [],
      });
      notify('Cảm ơn bạn đã đánh giá sản phẩm');
      const refreshed = await onReviewed();
      setSelectedId(refreshed.items.find((item) => !item.reviewed)?.id || null);
    } catch (reviewError) {
      setError(reviewError.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <section
        className="review-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="Đánh giá sản phẩm"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <button className="modal-close" onClick={onClose} title="Đóng">
          <X />
        </button>
        <div className="review-dialog-heading">
          <span className="eyebrow">Đơn {detail.order.order_number}</span>
          <h2>Đánh giá sản phẩm</h2>
          <p>Chia sẻ trải nghiệm thực tế để giúp những người mua khác.</p>
        </div>
        <div className="review-item-list">
          {detail.items.map((item) => (
            <button
              type="button"
              key={item.id}
              className={selectedId === item.id ? 'selected' : ''}
              disabled={item.reviewed}
              onClick={() => setSelectedId(item.id)}
            >
              <img src={item.image_url} alt="" />
              <span>
                <strong>{item.product_name}</strong>
                <small>{item.variant_name}</small>
              </span>
              {item.reviewed && <b>Đã đánh giá</b>}
            </button>
          ))}
        </div>
        {selectedItem ? (
          <form className="review-form" onSubmit={submit}>
            <label>Chất lượng sản phẩm</label>
            <div className="star-rating" aria-label={`${rating} sao`}>
              {[1, 2, 3, 4, 5].map((value) => (
                <button
                  type="button"
                  key={value}
                  className={value <= rating ? 'active' : ''}
                  onClick={() => setRating(value)}
                  title={`${value} sao`}
                >
                  <Star fill={value <= rating ? 'currentColor' : 'none'} />
                </button>
              ))}
            </div>
            <label>
              Tiêu đề
              <input
                name="title"
                maxLength="160"
                placeholder="Tóm tắt trải nghiệm"
              />
            </label>
            <label>
              Nhận xét
              <textarea
                name="content"
                rows="4"
                maxLength="3000"
                placeholder="Sản phẩm có đúng mô tả và đáp ứng mong đợi của bạn không?"
              />
            </label>
            <label>
              URL hình ảnh minh họa
              <input name="media_url" type="url" placeholder="https://..." />
            </label>
            {error && <p className="form-error">{error}</p>}
            <button className="primary-button" disabled={busy}>
              {busy ? 'Đang gửi...' : 'Gửi đánh giá'}
            </button>
          </form>
        ) : (
          <EmptyState
            title="Đơn hàng đã được đánh giá"
            message="Bạn đã hoàn tất đánh giá cho tất cả sản phẩm trong đơn này."
          />
        )}
      </section>
    </div>
  );
}

function ProfilePane({ user, notify }) {
  const [addresses, setAddresses] = useState([]);
  async function loadAddresses() {
    try {
      setAddresses(await commerceApi.addresses());
    } catch (error) {
      notify(error.message);
    }
  }
  useEffect(() => {
    loadAddresses();
  }, []);
  async function updateProfile(event) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const updated = await commerceApi.updateProfile({
        full_name: form.full_name,
        phone: form.phone || null,
      });
      saveSession({ ...getSession(), user: updated });
      notify('Đã cập nhật hồ sơ');
    } catch (error) {
      notify(error.message);
    }
  }
  async function addAddress(event) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    try {
      await commerceApi.createAddress({
        label: form.label,
        receiver_name: form.receiver_name,
        phone: form.phone,
        address_line: form.address_line,
        ward: form.ward || null,
        district: form.district || null,
        city: form.city,
        postal_code: null,
        is_default: form.is_default === 'on',
      });
      event.currentTarget.reset();
      await loadAddresses();
      notify('Đã thêm địa chỉ');
    } catch (error) {
      notify(error.message);
    }
  }
  return (
    <div className="profile-layout">
      <section>
        <SectionHeading title="Thông tin cá nhân" />
        <form className="form-stack" onSubmit={updateProfile}>
          <label>
            Họ và tên
            <input name="full_name" defaultValue={user.full_name} required />
          </label>
          <label>
            Số điện thoại
            <input name="phone" defaultValue={user.phone || ''} />
          </label>
          <button className="primary-button">Lưu hồ sơ</button>
        </form>
      </section>
      <section>
        <SectionHeading title="Sổ địa chỉ" />
        <div className="address-list">
          {addresses.map((address) => (
            <div key={address.id}>
              <strong>
                {address.label}
                {address.is_default ? ' · Mặc định' : ''}
              </strong>
              <span>
                {address.receiver_name} · {address.phone}
              </span>
              <p>
                {address.address_line}, {address.district}, {address.city}
              </p>
            </div>
          ))}
        </div>
        <form className="form-stack" onSubmit={addAddress}>
          <label>
            Nhãn địa chỉ
            <input name="label" defaultValue="Nhà riêng" required />
          </label>
          <label>
            Người nhận
            <input name="receiver_name" required />
          </label>
          <label>
            Số điện thoại
            <input name="phone" required />
          </label>
          <label>
            Địa chỉ
            <input name="address_line" required />
          </label>
          <label>
            Phường/Xã
            <input name="ward" />
          </label>
          <label>
            Quận/Huyện
            <input name="district" />
          </label>
          <label>
            Tỉnh/Thành phố
            <input name="city" required />
          </label>
          <label className="checkbox-label">
            <input name="is_default" type="checkbox" />
            Đặt làm mặc định
          </label>
          <button className="primary-button">Thêm địa chỉ</button>
        </form>
      </section>
    </div>
  );
}

function SellerCenter({ facets, notify, onBack }) {
  const [tab, setTab] = useState('overview');
  const [data, setData] = useState(null);
  const [products, setProducts] = useState([]);
  const [orders, setOrders] = useState([]);
  const [forecasts, setForecasts] = useState({ items: [], generated: false });
  async function load() {
    try {
      const [dashboard, productRows, orderRows, forecastRows] = await Promise.all([
        commerceApi.sellerDashboard(),
        commerceApi.sellerProducts(),
        commerceApi.sellerOrders(),
        commerceApi.sellerForecasts(),
      ]);
      setData(dashboard);
      setProducts(productRows);
      setOrders(orderRows);
      setForecasts(forecastRows);
    } catch (e) {
      notify(e.message);
    }
  }
  useEffect(() => {
    load();
    window.addEventListener('commerce:data-changed', load);
    return () => window.removeEventListener('commerce:data-changed', load);
  }, []);
  return (
    <>
      <Workspace
        title="Seller Center"
        subtitle={data?.store?.name || 'Quản lý gian hàng'}
        onBack={onBack}
        tabs={[
          ['overview', 'Tổng quan'],
          ['products', 'Sản phẩm'],
          ['orders', 'Đơn hàng'],
          ['forecasts', 'Dự báo tồn kho'],
          ['new', 'Đăng sản phẩm'],
        ]}
        active={tab}
        onTab={setTab}
      >
      {data?.store?.status !== 'approved' && (
        <div className="status-notice">
          Gian hàng đang ở trạng thái{' '}
          <strong>{data?.store?.status || 'pending'}</strong>. Sản phẩm chỉ hiển
          thị sau khi được Admin xét duyệt.
        </div>
      )}
      {tab === 'overview' && data && (
        <>
          <div className="metric-grid">
            <Metric
              label="GMV 30 ngày"
              value={money.format(data.orders.gmv_30d)}
            />
            <Metric label="Chờ xác nhận" value={data.orders.pending_orders} />
            <Metric label="Đang xử lý" value={data.orders.processing_orders} />
            <Metric
              label="Sắp hết hàng"
              value={data.inventory.low_stock_variants}
            />
          </div>
          <SectionHeading title="Hiệu suất 14 ngày" />
          <div className="simple-bars">
            {data.trend.map((point) => (
              <div
                key={point.date}
                title={money.format(point.gmv)}
                style={{
                  height: `${Math.max(8, Math.min(100, Number(point.gmv) / 100000))}%`,
                }}
              >
                <span>{new Date(point.date).getDate()}</span>
              </div>
            ))}
          </div>
        </>
      )}
      {tab === 'products' && (
        <DataTable
          columns={['Sản phẩm', 'Trạng thái', 'Giá từ', 'Tồn kho']}
          rows={products.map((p) => [
            <span className="table-product">
              <img src={p.image_url} />
              {p.name}
            </span>,
            <StatusBadge value={p.status} />,
            money.format(p.min_price),
            p.available_stock,
          ])}
          empty="Chưa có sản phẩm"
        />
      )}
      {tab === 'orders' && (
        <DataTable
          columns={[
            'Mã đơn',
            'Khách hàng',
            'Trạng thái',
            'Tổng tiền',
            'Thao tác',
          ]}
          rows={orders.map((o) => [
            o.order_number,
            o.customer_name || 'Khách vãng lai',
            <StatusBadge value={o.status} />,
            money.format(o.total_amount),
            <SellerOrderAction order={o} onDone={load} notify={notify} />,
          ])}
          empty="Chưa có đơn hàng"
        />
      )}
      {tab === 'forecasts' && (
        <>
          <div className="forecast-summary">
            <div>
              <BarChart3 />
              <span>
                <strong>Dự báo nhu cầu theo SKU</strong>
                <small>Nguồn hiện tại: {forecasts.generated ? 'ML model' : 'baseline vận tốc bán hàng'}</small>
              </span>
            </div>
            <StatusBadge value={forecasts.generated ? 'active' : 'pending'} />
          </div>
          <DataTable
            columns={['Sản phẩm / SKU', 'Tồn kho', '7 ngày', '30 ngày', 'Ngày tới hết', 'Đề xuất nhập']}
            rows={forecasts.items.map((item) => [
              <span>{item.product_name}<small>{item.sku} · {item.variant_name}</small></span>,
              item.available_stock,
              Number(item.forecast_7d).toFixed(1),
              Number(item.forecast_30d).toFixed(1),
              item.days_until_stockout == null ? 'Chưa xác định' : `${Number(item.days_until_stockout).toFixed(1)} ngày`,
              <strong>{item.recommended_restock}</strong>,
            ])}
            empty="Chưa có SKU để dự báo"
          />
        </>
      )}
      {tab === 'new' && (
        <ProductForm
          facets={facets}
          onCreated={() => {
            load();
            setTab('products');
            notify('Sản phẩm đã gửi kiểm duyệt');
          }}
        />
      )}
      </Workspace>
    </>
  );
}

function CommerceAssistant({ role, notify, onChanged }) {
  const [messages, setMessages] = useState([]);
  const [busy, setBusy] = useState(false);
  const [actions, setActions] = useState([]);
  const [open, setOpen] = useState(false);
  const presets = role === 'seller'
    ? ['Việc gì cần ưu tiên hôm nay?', 'SKU nào cần nhập thêm?', 'Tóm tắt đánh giá tiêu cực']
    : ['Đơn gần nhất của tôi đang ở đâu?', 'Tôi có đơn nào có thể hủy?', 'Đơn nào có thể trả hàng?'];

  useEffect(() => {
    if (!open) return undefined;
    const closeOnEscape = (event) => {
      if (event.key === 'Escape') setOpen(false);
    };
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [open]);

  async function ask(question) {
    const cleanQuestion = question.trim();
    if (!cleanQuestion || busy) return;
    setMessages((items) => [...items, { role: 'user', text: cleanQuestion }]);
    setBusy(true);
    try {
      const result = role === 'seller'
        ? await commerceApi.sellerAssistant(cleanQuestion)
        : await commerceApi.customerAssistant(cleanQuestion);
      setMessages((items) => [...items, { role: 'agent', text: result.answer, model: result.model }]);
      setActions(result.suggested_actions || []);
    } catch (error) {
      notify(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function runAction(action) {
    if (action.type !== 'cancel_order') {
      notify('Đề xuất đã được ghi nhận; hãy kiểm tra dữ liệu trước khi thực hiện');
      return;
    }
    if (!window.confirm(`Xác nhận ${action.label.toLowerCase()}?`)) return;
    try {
      await commerceApi.cancelOrder(action.order_id);
      notify('Đã hủy đơn hàng');
      setActions([]);
      await onChanged?.();
    } catch (error) {
      notify(error.message);
    }
  }

  return (
    <aside className={`assistant-widget${open ? ' is-open' : ''}`}>
      {open && (
        <section
          className="commerce-assistant"
          role="dialog"
          aria-label={role === 'seller' ? 'Seller Copilot' : 'Trợ lý đơn hàng'}
        >
          <header>
            <span className="assistant-header-icon" aria-hidden="true">
              <MessageCircle />
            </span>
            <div>
              <h2>{role === 'seller' ? 'Seller Copilot' : 'Trợ lý đơn hàng'}</h2>
              <span>{role === 'seller' ? 'Phân tích gian hàng' : 'Hỗ trợ theo dữ liệu tài khoản'}</span>
            </div>
            <button
              className="assistant-close"
              type="button"
              onClick={() => setOpen(false)}
              title="Đóng chat"
              aria-label="Đóng chat"
            >
              <X />
            </button>
          </header>
          {!messages.length && (
            <div className="assistant-presets">
              {presets.map((preset) => <button key={preset} onClick={() => ask(preset)}>{preset}</button>)}
            </div>
          )}
          <div className="assistant-messages" aria-live="polite">
            {messages.map((message, index) => (
              <div className={message.role} key={`${message.role}-${index}`}>
                <p>{message.text}</p>
                {message.model && <small>{message.model}</small>}
              </div>
            ))}
            {busy && <div className="agent"><p>Đang phân tích dữ liệu...</p></div>}
          </div>
          {!!actions.length && (
            <div className="assistant-actions">
              {actions.map((action, index) => (
                <button key={`${action.type}-${index}`} onClick={() => runAction(action)}>
                  {action.label}
                </button>
              ))}
            </div>
          )}
          <form
            className="assistant-compose"
            onSubmit={(event) => {
              event.preventDefault();
              const input = event.currentTarget.elements.question;
              const question = input.value;
              if (!question.trim() || busy) return;
              ask(question);
              input.value = '';
            }}
          >
            <input name="question" maxLength="2000" placeholder="Nhập câu hỏi..." autoComplete="off" />
            <button className="primary-button" disabled={busy} title="Gửi" aria-label="Gửi tin nhắn"><Send size={17} /></button>
          </form>
        </section>
      )}
      <button
        className="assistant-launcher"
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        aria-label={open ? 'Thu gọn chat' : role === 'seller' ? 'Mở Seller Copilot' : 'Mở trợ lý đơn hàng'}
        title={open ? 'Thu gọn chat' : role === 'seller' ? 'Mở Seller Copilot' : 'Mở trợ lý đơn hàng'}
      >
        <MessageCircle />
      </button>
    </aside>
  );
}

function ProductForm({ facets, onCreated }) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const f = Object.fromEntries(new FormData(event.currentTarget));
    try {
      await commerceApi.sellerCreateProduct({
        name: f.name,
        category_id: Number(f.category_id),
        brand_id: f.brand_id ? Number(f.brand_id) : null,
        short_description: f.short_description,
        description: f.description,
        specifications: {},
        image_urls: [f.image_url],
        variants: [
          {
            sku: f.sku,
            title: f.variant_title,
            attributes: {},
            price: Number(f.price),
            compare_at_price: f.compare_at_price
              ? Number(f.compare_at_price)
              : null,
            stock_quantity: Number(f.stock_quantity),
            low_stock_threshold: 5,
          },
        ],
        submit_for_review: true,
      });
      onCreated();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="product-form" onSubmit={submit}>
      <SectionHeading title="Đăng sản phẩm mới" />
      <div className="form-grid">
        <label className="wide">
          Tên sản phẩm
          <input name="name" required minLength="3" />
        </label>
        <label>
          Danh mục
          <select name="category_id" required>
            <option value="">Chọn danh mục</option>
            {facets.categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Thương hiệu
          <select name="brand_id">
            <option value="">Không có</option>
            {facets.brands.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
        </label>
        <label className="wide">
          Mô tả ngắn
          <input name="short_description" maxLength="500" />
        </label>
        <label className="wide">
          Mô tả chi tiết
          <textarea name="description" rows="5" />
        </label>
        <label className="wide">
          URL hình ảnh
          <input name="image_url" type="url" required />
        </label>
        <label>
          SKU
          <input name="sku" required />
        </label>
        <label>
          Phân loại
          <input name="variant_title" defaultValue="Mặc định" required />
        </label>
        <label>
          Giá bán
          <input name="price" type="number" min="1" required />
        </label>
        <label>
          Giá niêm yết
          <input name="compare_at_price" type="number" min="1" />
        </label>
        <label>
          Tồn kho
          <input
            name="stock_quantity"
            type="number"
            min="0"
            defaultValue="10"
            required
          />
        </label>
      </div>
      {error && <p className="form-error">{error}</p>}
      <button className="primary-button" disabled={busy}>
        {busy ? 'Đang gửi...' : 'Gửi kiểm duyệt'}
      </button>
    </form>
  );
}

function SellerOrderAction({ order, onDone, notify }) {
  const next = {
    pending_confirmation: 'confirmed',
    confirmed: 'processing',
    processing: 'ready_to_ship',
    ready_to_ship: 'shipping',
    shipping: 'delivered',
  }[order.status];
  if (!next) return <span>—</span>;
  return (
    <button
      className="table-action"
      onClick={async () => {
        try {
          await commerceApi.sellerOrderStatus(order.id, {
            status: next,
            tracking_number: null,
            carrier: null,
            note: '',
          });
          await onDone();
        } catch (e) {
          notify(e.message);
        }
      }}
    >
      Chuyển sang {next}
    </button>
  );
}

function AdminConsole({ notify, onBack }) {
  const [tab, setTab] = useState('operations');
  const [dashboard, setDashboard] = useState(null);
  const [stores, setStores] = useState([]);
  const [products, setProducts] = useState([]);
  const [users, setUsers] = useState([]);
  const [productStatus, setProductStatus] = useState('all');
  const [userQuery, setUserQuery] = useState('');
  async function load() {
    try {
      const [d, s, p, u] = await Promise.all([
        commerceApi.adminDashboard(),
        commerceApi.adminStores('pending'),
        commerceApi.adminProducts(),
        commerceApi.adminUsers(),
      ]);
      setDashboard(d);
      setStores(s);
      setProducts(p);
      setUsers(u);
    } catch (e) {
      notify(e.message);
    }
  }
  useEffect(() => {
    load();
  }, []);
  async function moderate(kind, id, status) {
    try {
      if (kind === 'store') await commerceApi.moderateStore(id, status);
      else await commerceApi.moderateProduct(id, status);
      await load();
      notify('Đã cập nhật kết quả kiểm duyệt');
    } catch (e) {
      notify(e.message);
    }
  }
  async function updateUserStatus(id, status) {
    try {
      await commerceApi.adminUserStatus(id, status);
      await load();
      notify(
        status === 'active' ? 'Đã kích hoạt tài khoản' : 'Đã tạm khóa tài khoản'
      );
    } catch (error) {
      notify(error.message);
    }
  }
  const visibleProducts = products.filter(
    (product) => productStatus === 'all' || product.status === productStatus
  );
  const normalizedQuery = userQuery.trim().toLowerCase();
  const visibleUsers = users.filter(
    (account) =>
      !normalizedQuery ||
      [account.full_name, account.email, account.phone, account.role]
        .filter(Boolean)
        .some((value) => String(value).toLowerCase().includes(normalizedQuery))
  );
  return (
    <Workspace
      title="Trung tâm quản trị"
      subtitle="Vận hành, người dùng và danh mục sản phẩm"
      onBack={onBack}
      tabs={[
        ['operations', 'Trung tâm vận hành'],
        ['users', `Người dùng (${users.length})`],
        ['products', `Sản phẩm (${products.length})`],
        ['stores', `Gian hàng chờ duyệt (${stores.length})`],
      ]}
      active={tab}
      onTab={setTab}
    >
      {tab === 'operations' && dashboard && (
        <>
          <div className="metric-grid">
            <Metric
              label="GMV 30 ngày"
              value={money.format(dashboard.metrics.gmv_30d)}
            />
            <Metric
              label="Người dùng hoạt động"
              value={dashboard.metrics.active_users}
            />
            <Metric
              label="Gian hàng chờ duyệt"
              value={dashboard.metrics.pending_stores}
            />
            <Metric
              label="Sản phẩm chờ duyệt"
              value={dashboard.metrics.pending_products}
            />
          </div>
          <SectionHeading title="Quản trị cần xử lý" />
          <div className="admin-queue">
            <div>
              <Store />
              <strong>{stores.length}</strong>
              <span>Hồ sơ người bán</span>
            </div>
            <div>
              <Package />
              <strong>
                {
                  products.filter((product) => product.status === 'pending')
                    .length
                }
              </strong>
              <span>Sản phẩm kiểm duyệt</span>
            </div>
            <div>
              <ShoppingBag />
              <strong>{dashboard.metrics.pending_returns}</strong>
              <span>Yêu cầu trả hàng</span>
            </div>
          </div>
          <section className="admin-operation-panel">
            <div>
              <BarChart3 />
              <span>
                <strong>Giám sát dữ liệu và hệ thống</strong>
                <small>
                  Theo dõi Kafka, chất lượng dữ liệu, dự đoán và cảnh báo sự cố.
                </small>
              </span>
            </div>
            <button
              className="primary-button"
              onClick={() => window.location.assign('/ops')}
            >
              <LayoutDashboard size={17} />
              Mở trung tâm vận hành
            </button>
          </section>
        </>
      )}
      {tab === 'stores' && (
        <DataTable
          columns={['Gian hàng', 'Chủ sở hữu', 'Ngày đăng ký', 'Xử lý']}
          rows={stores.map((s) => [
            s.name,
            <span>
              {s.owner_name}
              <small>{s.owner_email}</small>
            </span>,
            new Date(s.created_at).toLocaleDateString('vi-VN'),
            <ModerationActions
              onApprove={() => moderate('store', s.public_id, 'active')}
              onReject={() => moderate('store', s.public_id, 'rejected')}
            />,
          ])}
          empty="Không có gian hàng chờ duyệt"
        />
      )}
      {tab === 'products' && (
        <>
          <div className="admin-toolbar">
            <div>
              <strong>Quản lý sản phẩm</strong>
              <span>Kiểm duyệt và kiểm soát trạng thái hiển thị trên sàn.</span>
            </div>
            <label>
              Trạng thái
              <select
                value={productStatus}
                onChange={(event) => setProductStatus(event.target.value)}
              >
                <option value="all">Tất cả</option>
                <option value="pending">Chờ duyệt</option>
                <option value="active">Đang bán</option>
                <option value="rejected">Từ chối</option>
                <option value="archived">Lưu trữ</option>
              </select>
            </label>
          </div>
          <DataTable
            columns={['Sản phẩm', 'Gian hàng', 'Trạng thái', 'Xử lý']}
            rows={visibleProducts.map((p) => [
              <span className="table-product">
                <img src={p.image_url} alt="" />
                <span>
                  {p.name}
                  <small>{p.category_name}</small>
                </span>
              </span>,
              p.store_name,
              <StatusBadge value={p.status} />,
              <ProductAdminActions
                product={p}
                onModerate={(status) => moderate('product', p.id, status)}
              />,
            ])}
            empty="Không có sản phẩm phù hợp"
          />
        </>
      )}
      {tab === 'users' && (
        <>
          <div className="admin-toolbar">
            <div>
              <strong>Quản lý người dùng</strong>
              <span>
                Tìm kiếm, theo dõi vai trò và kiểm soát quyền truy cập.
              </span>
            </div>
            <label className="admin-search">
              <Search size={16} />
              <input
                value={userQuery}
                onChange={(event) => setUserQuery(event.target.value)}
                placeholder="Tìm tên, email, vai trò..."
              />
            </label>
          </div>
          <DataTable
            columns={[
              'Người dùng',
              'Vai trò',
              'Trạng thái',
              'Tham gia',
              'Xử lý',
            ]}
            rows={visibleUsers.map((u) => [
              <span>
                {u.full_name}
                <small>{u.email}</small>
              </span>,
              u.role,
              <StatusBadge value={u.status} />,
              new Date(u.created_at).toLocaleDateString('vi-VN'),
              u.role === 'admin' ? (
                <span className="protected-account">Tài khoản bảo vệ</span>
              ) : (
                <button
                  className="table-action"
                  onClick={() =>
                    updateUserStatus(
                      u.id,
                      u.status === 'active' ? 'suspended' : 'active'
                    )
                  }
                >
                  {u.status === 'active' ? 'Tạm khóa' : 'Kích hoạt'}
                </button>
              ),
            ])}
            empty="Không tìm thấy người dùng"
          />
        </>
      )}
    </Workspace>
  );
}

function ProductAdminActions({ product, onModerate }) {
  if (product.status === 'pending') {
    return (
      <ModerationActions
        onApprove={() => onModerate('active')}
        onReject={() => onModerate('rejected')}
      />
    );
  }
  return (
    <button
      className="table-action"
      onClick={() =>
        onModerate(product.status === 'active' ? 'archived' : 'active')
      }
    >
      {product.status === 'active' ? 'Ngừng hiển thị' : 'Kích hoạt'}
    </button>
  );
}

function Workspace({ title, subtitle, onBack, tabs, active, onTab, children }) {
  return (
    <main className="workspace">
      <div className="workspace-heading">
        <button onClick={onBack}>
          <ArrowLeft />
        </button>
        <div>
          <h1>{title}</h1>
          <p>{subtitle}</p>
        </div>
      </div>
      <div className="workspace-tabs">
        {tabs.map(([key, label]) => (
          <button
            key={key}
            className={active === key ? 'active' : ''}
            onClick={() => onTab(key)}
          >
            {label}
          </button>
        ))}
      </div>
      <section className="workspace-content">{children}</section>
    </main>
  );
}
function Metric({ label, value }) {
  return (
    <div className="metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}
function StatusBadge({ value }) {
  return (
    <span className={`status-badge status-${value}`}>
      {String(value).replaceAll('_', ' ')}
    </span>
  );
}
function SectionHeading({ title }) {
  return (
    <div className="section-heading">
      <h2>{title}</h2>
    </div>
  );
}
function ModerationActions({ onApprove, onReject }) {
  return (
    <div className="moderation-actions">
      <button onClick={onApprove}>
        <Check />
        Duyệt
      </button>
      <button onClick={onReject}>
        <X />
        Từ chối
      </button>
    </div>
  );
}
function DataTable({ columns, rows, empty }) {
  const grid = {
    gridTemplateColumns: `repeat(${columns.length}, minmax(130px, 1fr))`,
  };
  return rows.length ? (
    <div className="data-table">
      <div className="data-table-head" style={grid}>
        {columns.map((c) => (
          <strong key={c}>{c}</strong>
        ))}
      </div>
      {rows.map((row, i) => (
        <div className="data-table-row" style={grid} key={i}>
          {row.map((cell, j) => (
            <div key={j}>{cell}</div>
          ))}
        </div>
      ))}
    </div>
  ) : (
    <EmptyState title={empty} message="Dữ liệu mới sẽ xuất hiện tại đây." />
  );
}
function EmptyState({ title, message }) {
  return (
    <div className="empty-state">
      <Package />
      <strong>{title}</strong>
      <p>{message}</p>
    </div>
  );
}
function ProductSkeleton() {
  return (
    <div className="product-grid">
      {Array.from({ length: 8 }, (_, i) => (
        <div className="product-skeleton" key={i}>
          <span />
          <i />
          <i />
          <b />
        </div>
      ))}
    </div>
  );
}
function SignInPrompt({ onAuth, onBack }) {
  return (
    <RolePrompt
      title="Tài khoản & đơn hàng"
      message="Đăng nhập để theo dõi đơn hàng, địa chỉ và danh sách yêu thích."
      onAuth={onAuth}
      onBack={onBack}
    />
  );
}
function RolePrompt({ title, message, onAuth, onBack }) {
  return (
    <main className="role-prompt">
      <button className="back-link" onClick={onBack}>
        <ArrowLeft />
        Quay lại cửa hàng
      </button>
      <div>
        <User />
        <h1>{title}</h1>
        <p>{message}</p>
        <button className="primary-button" onClick={onAuth}>
          Đăng nhập
        </button>
      </div>
    </main>
  );
}
