import { Outlet, useNavigate, useLocation } from 'react-router';
import { BadgeCheck, X } from 'lucide-react';
import { useState } from 'react';
import { Header } from '../../components/layout/Header';
import { Footer } from '../../components/layout/Footer';
import { CartDrawer } from '../../components/layout/CartDrawer';
import { useShop } from '../providers/ShopProvider';
import { useAuth } from '../providers/AuthProvider';
import { useMarketplace } from '../providers/MarketplaceProvider';
import { ChatWidget } from '../../components/chat/ChatWidget';

export function StorefrontLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const shop = useShop();
  const auth = useAuth();
  const market = useMarketplace();
  const [open, setOpen] = useState(false);

  const handleAccountClick = () => {
    if (!auth.isAuthenticated) {
      navigate('/auth/login', { state: { from: location.pathname + location.search } });
      return;
    }
    if (auth.isAdmin) {
      navigate('/admin');
    } else if (auth.isSeller) {
      navigate('/seller');
    } else {
      navigate('/account');
    }
  };

  return (
    <>
      <Header
        cartCount={shop.cartCount}
        wishlistCount={shop.wishlist.length}
        onOpenCart={() => setOpen(true)}
        onSearch={q => {
          if (q.trim()) market.setSearchHistory(h => [q.trim(), ...h.filter(x => x !== q.trim())].slice(0, 12));
          navigate(`/products${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''}`);
        }}
        onWishlist={() => navigate('/products?wishlist=1')}
        onAccount={handleAccountClick}
        accountName={auth.user?.name}
        isAdmin={auth.isAdmin}
        isSeller={auth.isSeller}
        isCustomer={auth.isCustomer}
        onLogout={() => {
          auth.logout();
          shop.notify('Đã đăng xuất thành công');
        }}
      />
      <Outlet />
      <Footer />
      <CartDrawer open={open} onClose={() => setOpen(false)} />
      <ChatWidget key={auth.user?.id ?? "guest"} />
      {shop.toast && (
        <div className="toast" role="status">
          <BadgeCheck size={18} />
          {shop.toast}
          <button onClick={shop.dismissToast} aria-label="Đóng thông báo">
            <X size={16} />
          </button>
        </div>
      )}
    </>
  );
}
