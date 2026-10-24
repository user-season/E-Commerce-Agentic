import { Outlet, useNavigate, useLocation } from 'react-router';
import { BadgeCheck, X } from 'lucide-react';
import { useState } from 'react';
import { Header } from '../../components/layout/Header';
import { Footer } from '../../components/layout/Footer';
import { CartDrawer } from '../../components/layout/CartDrawer';
import { useShop } from '../providers/ShopProvider';
import { useAuth } from '../providers/AuthProvider';
import {useMarketplace} from '../providers/MarketplaceProvider';
export function StorefrontLayout(){
  const navigate=useNavigate();const location=useLocation();const shop=useShop();const auth=useAuth();const market=useMarketplace();const [open,setOpen]=useState(false);
  return <>
    <Header cartCount={shop.cartCount} wishlistCount={shop.wishlist.length} onOpenCart={()=>setOpen(true)} onSearch={q=>{if(q.trim())market.setSearchHistory(h=>[q.trim(),...h.filter(x=>x!==q.trim())].slice(0,12));navigate(`/products${q.trim()?`?q=${encodeURIComponent(q.trim())}`:''}`)}} onWishlist={()=>navigate('/products?wishlist=1')} onAccount={()=>navigate('/auth/login',{state:{from:location.pathname+location.search}})} accountName={auth.user?.name} onLogout={()=>{auth.logout();shop.notify('Đã đăng xuất khỏi phiên demo')}}/>
    <Outlet/>
    <Footer/>
    <CartDrawer open={open} onClose={()=>setOpen(false)}/>
    {shop.toast&&<div className="toast" role="status"><BadgeCheck size={18}/>{shop.toast}<button onClick={shop.dismissToast} aria-label="Đóng thông báo"><X size={16}/></button></div>}
  </>;
}
