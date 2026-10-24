import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { defaultVariant, productById, type Product, type Variant, finalPrice } from '../../data/store';
import {useMarketplace} from './MarketplaceProvider';
import {useAuth} from './AuthProvider';

export type CartItem = { productId:number;variantId:string;quantity:number };
export type CartLine = CartItem & { key:string; product:Product; variant:Variant;unitPrice:number;lineTotal:number };
export type DemoOrder = {id:string;createdAt:string;addressId:string;shippingId:string;paymentId:string;voucherCode:string;subtotal:number;discount:number;shippingFee:number;total:number;lines:CartLine[];customerEmail?:string};
const CART_KEY='naoh:cart:v1';
const LEGACY_CART='nova-shop:cart:v1';
const WISHLIST_KEY='naoh:wishlist:v1';
const ORDERS_KEY='naoh:orders:v1';
const SELECTION_KEY='naoh:checkout-selection:v1';
export const cartItemKey=(productId:number,variantId:string)=>`${productId}::${variantId}`;
const getStored = (key:string):unknown=>{try{return JSON.parse(localStorage.getItem(key)||'null')}catch{return null}};
const validItem = (item:unknown):item is CartItem => {
  if(!item||typeof item!=='object')return false;
  const v=item as Partial<CartItem>;
  if(typeof v.productId!=='number'||!Number.isSafeInteger(v.productId)||v.productId<=0||typeof v.variantId!=='string'||typeof v.quantity!=='number'||!Number.isInteger(v.quantity)||v.quantity<=0)return false;
  return v.variantId.length>0;
};
function loadCart(): CartItem[] {
  const value=getStored(CART_KEY);
  if(Array.isArray(value))return value.filter(validItem).map((v:CartItem)=>({...v,quantity:Math.min(v.quantity,99)}));
  // One-time compatibility with the NOVA Shop cart (numeric product IDs).
  const legacy=getStored(LEGACY_CART);
  if(legacy&&typeof legacy==='object'&&!Array.isArray(legacy))return Object.entries(legacy).flatMap(([id,value])=>{
    const product=productById(Number(id));const variant=product&&defaultVariant(product);const amount=Number(value);
    return product&&variant&&Number.isInteger(amount)&&amount>0?[{productId:product.id,variantId:variant.id,quantity:Math.min(amount,variant.stock,99)}]:[];
  });
  return [];
}
function loadWishlist():number[]{const v=getStored(WISHLIST_KEY);return Array.isArray(v)?v.filter((id):id is number=>typeof id==='number'&&Boolean(productById(id))):[]}
const allOrders=():DemoOrder[]=>{const v=getStored(ORDERS_KEY);return Array.isArray(v)?v:[]};
const persist=(key:string,value:unknown)=>{try{localStorage.setItem(key,JSON.stringify(value))}catch{/* unavailable */}};
function readSelection():string[]|null {try{const v=JSON.parse(sessionStorage.getItem(SELECTION_KEY)||'null');return Array.isArray(v)?v.filter((x):x is string=>typeof x==='string'):null}catch{return null}}

type ShopContextValue={
  cartItems:CartItem[];cartLines:CartLine[];cartCount:number;
  addItem:(productId:number,quantity?:number,variantId?:string)=>void;
  setQuantity:(key:string,quantity:number)=>void;
  removeItems:(keys:string[])=>void;clearCart:()=>void;
  wishlist:number[];toggleWishlist:(id:number)=>void;
  toast:string;notify:(message:string)=>void;dismissToast:()=>void;
  prepareCheckout:(keys:string[])=>void;selectedCheckoutLines:()=>CartLine[];
  placeDemoOrder:(order:Omit<DemoOrder,'id'|'createdAt'|'lines'>,lines:CartLine[])=>DemoOrder;
  getDemoOrder:(id:string)=>DemoOrder|undefined;getDemoOrders:()=>DemoOrder[];
};
const ShopContext=createContext<ShopContextValue|null>(null);
export function ShopProvider({children}:{children:ReactNode}) {
  const market=useMarketplace();const auth=useAuth();const byId=(id:number)=>market.products.find(p=>p.id===id);
  const [cartItems,setCartItems]=useState<CartItem[]>(loadCart);
  const [wishlist,setWishlist]=useState<number[]>(loadWishlist);
  const [toast,setToast]=useState('');
  useEffect(()=>persist(CART_KEY,cartItems),[cartItems]);
  useEffect(()=>persist(WISHLIST_KEY,wishlist),[wishlist]);
  useEffect(()=>{if(!toast)return;const t=window.setTimeout(()=>setToast(''),3400);return()=>window.clearTimeout(t)},[toast]);
  const cartLines=useMemo(()=>cartItems.flatMap(item=>{
    const product=byId(item.productId);const variant=product?.variants.find(v=>v.id===item.variantId);
    if(!product||!variant||variant.stock<=0||!market.publicProducts.some(available=>available.id===product.id))return[];
    const quantity=Math.min(item.quantity,variant.stock,99);
    return [{...item,quantity,key:cartItemKey(product.id,variant.id),product,variant,unitPrice:finalPrice(product,variant.id),lineTotal:finalPrice(product,variant.id)*quantity}];
  }),[cartItems,market.products,market.publicProducts]);
  const addItem=(productId:number,quantity=1,variantId?:string)=>{
    const product=byId(productId);const variant=product?.variants.find(v=>v.id===variantId)??(product&&defaultVariant(product));
    if(!variant||!product||variant.stock<=0||!market.publicProducts.some(available=>available.id===productId)){setToast('Sản phẩm không khả dụng hoặc đã hết hàng');return;}
    const key=cartItemKey(product.id,variant.id);
    setCartItems(prev=>{const old=prev.find(p=>cartItemKey(p.productId,p.variantId)===key);const amount=Math.min(99,variant.stock,(old?.quantity??0)+Math.max(1,quantity));return old?prev.map(x=>cartItemKey(x.productId,x.variantId)===key?{...x,quantity:amount}:x):[...prev,{productId,variantId:variant.id,quantity:amount}];});
    setToast('Đã thêm sản phẩm vào giỏ hàng');
  };
  const setQuantity=(key:string,quantity:number)=>setCartItems(prev=>prev.flatMap(item=>{
    if(cartItemKey(item.productId,item.variantId)!==key)return[item];
    if(quantity<=0)return[];
    const stock=byId(item.productId)?.variants.find(v=>v.id===item.variantId)?.stock??0;
    return stock>0?[{...item,quantity:Math.max(1,Math.min(stock,99,Math.trunc(quantity)))}]:[];
  }));
  const removeItems=(keys:string[])=>setCartItems(prev=>prev.filter(item=>!keys.includes(cartItemKey(item.productId,item.variantId))));
  const clearCart=()=>setCartItems([]);
  const toggleWishlist=(id:number)=>setWishlist(prev=>prev.includes(id)?prev.filter(x=>x!==id):[...prev,id]);
  const prepareCheckout=(keys:string[])=>{try{sessionStorage.setItem(SELECTION_KEY,JSON.stringify(keys))}catch{/* fallback to all */}};
  const selectedCheckoutLines=()=>{const selected=readSelection();return selected===null?cartLines:cartLines.filter(line=>selected.includes(line.key))};
  const placeDemoOrder=(order:Omit<DemoOrder,'id'|'createdAt'|'lines'>,lines:CartLine[]):DemoOrder=>{
    const result:DemoOrder={...order,id:`DEMO-${Date.now()}`,createdAt:new Date().toISOString(),lines,customerEmail:auth.user?.email};
    persist(ORDERS_KEY,[result,...allOrders()].slice(0,30));
    market.setNotifications(x=>[{id:`order-${result.id}`,title:'Đã tạo đơn hàng demo',body:`Đơn ${result.id} được ghi nhận, tổng tiền ${result.total.toLocaleString('vi-VN')}đ.`,read:false,createdAt:result.createdAt},...x]);
    market.setProducts(current=>current.map(p=>({...p,variants:p.variants.map(v=>{const ordered=lines.filter(l=>l.productId===p.id&&l.variantId===v.id).reduce((sum,l)=>sum+l.quantity,0);return ordered?{...v,stock:Math.max(0,v.stock-ordered)}:v})})));
    removeItems(lines.map(line=>line.key));
    try{sessionStorage.removeItem(SELECTION_KEY)}catch{/* ignore */}
    return result;
  };
  const value:ShopContextValue={cartItems,cartLines,cartCount:cartLines.reduce((n,line)=>n+line.quantity,0),addItem,setQuantity,removeItems,clearCart,wishlist,toggleWishlist,toast,notify:setToast,dismissToast:()=>setToast(''),prepareCheckout,selectedCheckoutLines,placeDemoOrder,getDemoOrder:id=>allOrders().find(o=>o.id===id),getDemoOrders:()=>allOrders()};
  return <ShopContext.Provider value={value}>{children}</ShopContext.Provider>;
}
export function useShop(){const value=useContext(ShopContext);if(!value)throw new Error('useShop must be used inside ShopProvider');return value}
