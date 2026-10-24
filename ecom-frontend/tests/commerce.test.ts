import { describe, expect, it } from 'vitest';
import { products } from '../src/data/store';
import { shippingMethods } from '../src/data/checkout';
import {seedVouchers} from '../src/data/marketplace';
import { calculateCartTotals } from '../src/features/cart/utils/cartTotals';
import { getCheckoutTotals } from '../src/features/checkout/utils/checkoutTotals';
import { filterProducts } from '../src/features/product-listing/utils/filterProducts';
import type { CartLine } from '../src/app/providers/ShopProvider';
import type { ProductFilters } from '../src/features/product-listing/types';
const p=products[0];
const standard=p.variants[0];
const plus=p.variants[1];
const line=(variant:typeof standard,qty:number):CartLine=>({
  key:`${p.id}::${variant.id}`,productId:p.id,variantId:variant.id,
  product:p,variant,quantity:qty,unitPrice:p.price+variant.priceDelta,lineTotal:(p.price+variant.priceDelta)*qty
});
describe('NAOH price flow',()=>{
  it('calculates multiple SKU variants separately',()=>{
    const lines=[line(standard,2),line(plus,1)];
    const result=calculateCartTotals(lines);
    expect(result.subtotal).toBe(p.price*3+plus.priceDelta);
    expect(result.count).toBe(3);
  });
  it('applies NAOH50 once to an eligible order',()=>{
    const totals=getCheckoutTotals([line(plus,1)],shippingMethods[0],'naoh50',seedVouchers);
    expect(totals.discount).toBe(50000);
    expect(totals.shippingFee).toBe(0);
    expect(totals.total).toBe(totals.subtotal-50000);
  });
  it('recognizes invalid voucher without applying discount',()=>{
    expect(getCheckoutTotals([line(standard,1)],shippingMethods[0],'INVALID',seedVouchers).discount).toBe(0);
  });
});
describe('catalog filtering',()=>{
  const defaults:ProductFilters={query:'',categories:[],brands:[],shops:[],minPrice:null,maxPrice:null,minRating:0,inStock:false,sort:'featured',page:1};
  it('filters products by category',()=>{
    const filtered=filterProducts(products,{...defaults,categories:['Âm thanh']});
    expect(filtered.length).toBeGreaterThan(0);
    expect(filtered.every(v=>v.category==='Âm thanh')).toBe(true);
  });
  it('filters brand and store together',()=>{const filtered=filterProducts(products,{...defaults,brands:['Sony'],shops:['naoh-official']});expect(filtered).toHaveLength(1);expect(filtered[0].id).toBe(1)});
  it('filters sold-out products',()=>{
    const filtered=filterProducts(products,{...defaults,inStock:true});
    expect(filtered.every(v=>v.variants.some(s=>s.stock>0))).toBe(true);
  });
});
