import { describe, expect, it } from 'vitest';
import type { Product } from '../src/data/store';

// Product catalog data is API-backed; tests own deterministic fixtures instead
// of depending on the intentionally empty production catalog export.
const products: Product[] = [
  {
    id: 1, slug: 'sony-headphones', name: 'Tai nghe Sony', category: 'Âm thanh', brand: 'Sony',
    image: '', gallery: [], price: 1_000_000, rating: 0, reviews: 0, createdAt: '', sellerId: 'naoh-official',
    description: '', highlights: [], specifications: [],
    variants: [
      { id: 'sony-standard', label: 'Tiêu chuẩn', priceDelta: 0, stock: 5 },
      { id: 'sony-plus', label: 'Plus', priceDelta: 200_000, stock: 3 },
    ],
  },
  {
    id: 2, slug: 'jbl-speaker', name: 'Loa JBL', category: 'Âm thanh', brand: 'JBL',
    image: '', gallery: [], price: 800_000, rating: 0, reviews: 0, createdAt: '', sellerId: 'jbl-store',
    description: '', highlights: [], specifications: [],
    variants: [{ id: 'jbl-standard', label: 'Tiêu chuẩn', priceDelta: 0, stock: 2 }],
  },
  {
    id: 3, slug: 'sold-out-headphones', name: 'Tai nghe hết hàng', category: 'Âm thanh', brand: 'Sony',
    image: '', gallery: [], price: 500_000, rating: 0, reviews: 0, createdAt: '', sellerId: 'other-store',
    description: '', highlights: [], specifications: [],
    variants: [{ id: 'sony-sold-out', label: 'Tiêu chuẩn', priceDelta: 0, stock: 0 }],
  },
];
const p = products[0];
const standard = p.variants[0];
const plus = p.variants[1];
const line = (product: Product, variant: Product['variants'][number], qty: number): CartLine => ({
  key: `${product.id}::${variant.id}`, productId: product.id, variantId: variant.id,
  product, variant, quantity: qty, unitPrice: product.price + variant.priceDelta,
  lineTotal: (product.price + variant.priceDelta) * qty,
});
import { shippingMethods } from '../src/data/checkout';
import type { Voucher } from '../src/data/marketplace';

const seedVouchers: Voucher[] = [
  { id: 'naoh50', code: 'NAOH50', discount: 50_000, minSpend: 0, active: true, expires: '2099-12-31' },
];
import { calculateCartTotals } from '../src/features/cart/utils/cartTotals';
import { getCheckoutTotals } from '../src/features/checkout/utils/checkoutTotals';
import { filterProducts } from '../src/features/product-listing/utils/filterProducts';
import type { CartLine } from '../src/app/providers/ShopProvider';
import type { ProductFilters } from '../src/features/product-listing/types';
describe('NAOH price flow',()=>{
  it('calculates multiple SKU variants separately',()=>{
    const lines=[line(p,standard,2),line(p,plus,1)];
    const result=calculateCartTotals(lines);
    expect(result.subtotal).toBe(p.price*3+plus.priceDelta);
    expect(result.count).toBe(3);
  });
  it('applies NAOH50 once to an eligible order',()=>{
    const eligibleLine = line(p, plus, 1);
    const totals=getCheckoutTotals([eligibleLine],shippingMethods[0],'NAOH50',seedVouchers);
    expect(totals.discount).toBe(50000);
    expect(totals.shippingFee).toBe(0);
    expect(totals.total).toBe(totals.subtotal-50000);
  });
  it('recognizes invalid voucher without applying discount',()=>{
    expect(getCheckoutTotals([line(p,standard,1)],shippingMethods[0],'INVALID',seedVouchers).discount).toBe(0);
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
