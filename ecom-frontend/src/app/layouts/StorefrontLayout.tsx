import { Outlet, useNavigate, useLocation } from 'react-router';
import { useState } from 'react';
import { Header } from '../../components/layout/Header';
import { Footer } from '../../components/layout/Footer';
import { CartDrawer } from '../../components/layout/CartDrawer';
import { useShop } from '../providers/ShopProvider';
import { useAuth } from '../providers/AuthProvider';
import { useMarketplace } from '../providers/MarketplaceProvider';
import { ChatWidget } from '../../components/chat/ChatWidget';
import { ToastViewport } from '../../components/ui/ToastViewport';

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
          navigate(`/products${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''}`);
        }}
        onWishlist={() => navigate('/account/wishlist')}
        onAccount={handleAccountClick}
        accountName={auth.user?.name}
        isAdmin={auth.isAdmin}
        isSeller={auth.isSeller}
        isCustomer={auth.isCustomer}
        categories={market.categories}
        onLogout={() => {
          auth.logout();
          shop.notify('Đã đăng xuất thành công');
        }}
      />
      <Outlet />
      <Footer />
      <CartDrawer open={open} onClose={() => setOpen(false)} />
      <ChatWidget
        key={auth.user?.id ?? "anonymous"}
        onActionSuccess={(actionType) => {
          if (actionType === "add_to_cart") {
            void shop.refreshCart?.();
          }
        }}
      />
      <ToastViewport legacyMessage={shop.toast} onDismissLegacy={shop.dismissToast} />
    </>
  );
}
