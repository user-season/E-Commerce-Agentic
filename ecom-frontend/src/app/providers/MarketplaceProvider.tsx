import {createContext,useContext,useEffect,useMemo,useState,type Dispatch,type ReactNode,type SetStateAction} from 'react';
import {demoAddresses} from '../../data/checkout';
import {initialProducts,initialProductStatus,seedCustomers,seedMessages,seedNotices,seedReviews,seedSearches,seedShops,seedStaff,seedVouchers,type Address,type Audit,type Customer,type Message,type Notice,type ProductStatus,type ReturnTicket,type Review,type Shop,type Staff,type Voucher} from '../../data/marketplace';
import type {Product} from '../../data/store';

function persistent<T>(key:string,initial:T):[T,Dispatch<SetStateAction<T>>]{
  // React hook wrapping safe local demo persistence, never store credentials.
  const [value,setValue]=useState<T>(()=>{try{const raw=localStorage.getItem(`naoh:ui:${key}`);return raw?JSON.parse(raw) as T:initial}catch{return initial}});
  useEffect(()=>{try{localStorage.setItem(`naoh:ui:${key}`,JSON.stringify(value))}catch{/* private mode */}},[key,value]);
  return [value,setValue];
}
export type MarketplaceContextValue={
  products:Product[];setProducts:Dispatch<SetStateAction<Product[]>>;productStatuses:Record<number,ProductStatus>;setProductStatuses:Dispatch<SetStateAction<Record<number,ProductStatus>>>;publicProducts:Product[];
  shops:Shop[];setShops:Dispatch<SetStateAction<Shop[]>>;customers:Customer[];setCustomers:Dispatch<SetStateAction<Customer[]>>;
  staff:Staff[];setStaff:Dispatch<SetStateAction<Staff[]>>;reviews:Review[];setReviews:Dispatch<SetStateAction<Review[]>>;
  returns:ReturnTicket[];setReturns:Dispatch<SetStateAction<ReturnTicket[]>>;vouchers:Voucher[];setVouchers:Dispatch<SetStateAction<Voucher[]>>;
  messages:Message[];setMessages:Dispatch<SetStateAction<Message[]>>;notifications:Notice[];setNotifications:Dispatch<SetStateAction<Notice[]>>;
  addresses:Address[];setAddresses:Dispatch<SetStateAction<Address[]>>;searchHistory:string[];setSearchHistory:Dispatch<SetStateAction<string[]>>;
  followedShops:string[];setFollowedShops:Dispatch<SetStateAction<string[]>>;savedVouchers:string[];setSavedVouchers:Dispatch<SetStateAction<string[]>>;
  orderStatuses:Record<string,string>;setOrderStatuses:Dispatch<SetStateAction<Record<string,string>>>;
  audit:Audit[];record:(action:string,actor?:string)=>void;
  categories:string[];setCategories:Dispatch<SetStateAction<string[]>>;brands:string[];setBrands:Dispatch<SetStateAction<string[]>>;
  platformNotice:string;setPlatformNotice:Dispatch<SetStateAction<string>>;
};
const Context=createContext<MarketplaceContextValue|null>(null);
export function MarketplaceProvider({children}:{children:ReactNode}){
  const [products,setProducts]=persistent('products:v2',initialProducts);
  const [productStatuses,setProductStatuses]=persistent('product-status:v1',initialProductStatus);
  const [shops,setShops]=persistent('shops:v1',seedShops);
  const [customers,setCustomers]=persistent('customers:v1',seedCustomers);
  const [staff,setStaff]=persistent('staff:v1',seedStaff);
  const [reviews,setReviews]=persistent('reviews:v1',seedReviews);
  const [returns,setReturns]=persistent<ReturnTicket[]>('returns:v1',[]);
  const [vouchers,setVouchers]=persistent('vouchers:v1',seedVouchers);
  const [messages,setMessages]=persistent('messages:v1',seedMessages);
  const [notifications,setNotifications]=persistent('notifications:v1',seedNotices);
  const [addresses,setAddresses]=persistent('addresses:v1',demoAddresses);
  const [searchHistory,setSearchHistory]=persistent('searches:v1',seedSearches);
  const [followedShops,setFollowedShops]=persistent<string[]>('follows:v1',[]);
  const [savedVouchers,setSavedVouchers]=persistent<string[]>('saved-vouchers:v1',[]);
  const [orderStatuses,setOrderStatuses]=persistent<Record<string,string>>('order-status:v1',{});
  const [audit,setAudit]=persistent<Audit[]>('audit:v1',[]);
  const [categories,setCategories]=persistent('categories:v1',['Âm thanh','Đồng hồ','Máy ảnh','Điện thoại','Phụ kiện','Laptop']);
  const [brands,setBrands]=persistent('brands:v1',Array.from(new Set(initialProducts.map(p=>p.brand))));
  const [platformNotice,setPlatformNotice]=persistent('platform-message:v1','Chào mừng bạn đến NAOH Shop!');
  const publicProducts=useMemo(()=>products.filter(p=>productStatuses[p.id]==='published'&&shops.some(s=>s.id===p.sellerId&&s.status==='approved')),[products,productStatuses,shops]);
  const record=(action:string,actor='demo')=>setAudit(p=>[{id:String(Date.now())+Math.random(),action,actor,time:new Date().toISOString()},...p].slice(0,200));
  return <Context.Provider value={{products,setProducts,productStatuses,setProductStatuses,publicProducts,shops,setShops,customers,setCustomers,staff,setStaff,reviews,setReviews,returns,setReturns,vouchers,setVouchers,messages,setMessages,notifications,setNotifications,addresses,setAddresses,searchHistory,setSearchHistory,followedShops,setFollowedShops,savedVouchers,setSavedVouchers,orderStatuses,setOrderStatuses,audit,record,categories,setCategories,brands,setBrands,platformNotice,setPlatformNotice}}>{children}</Context.Provider>;
}
export function useMarketplace(){const c=useContext(Context);if(!c)throw new Error('MarketplaceProvider missing');return c}
