import { X } from 'lucide-react';
import { useMarketplace } from '../../../app/providers/MarketplaceProvider';
import type { ProductFilters } from '../types';

type Props = {
  filters: ProductFilters;
  update: (key: string, value: string | string[] | null) => void;
  clear: () => void;
  mobileOpen: boolean;
  onClose: () => void;
};
export function FilterSidebar({ filters, update, clear, mobileOpen, onClose }: Props) {
  const m = useMarketplace();
  const uniqueCategories = m.categories;
  return <>
    {mobileOpen && <button className="listing-filter-backdrop" onClick={onClose} aria-label="Đóng bộ lọc" />}
    <aside className={`listing-sidebar ${mobileOpen ? 'is-open' : ''}`} aria-label="Bộ lọc sản phẩm">
      <div className="listing-sidebar-heading"><h2>Bộ lọc</h2><button className="listing-close-mobile" aria-label="Đóng" onClick={onClose}><X size={21} /></button></div>
      <div className="listing-filter-group"><h3>Danh mục</h3>{uniqueCategories.map(category => <label className="listing-check" key={category}><input type="checkbox" checked={filters.categories.includes(category)} onChange={event => update('category', event.target.checked ? [...filters.categories, category] : filters.categories.filter(c => c !== category))} /><span>{category}</span></label>)}</div>
      <div className="listing-filter-group"><h3>Thương hiệu</h3>{m.brands.map(brand => <label className="listing-check" key={brand}><input type="checkbox" checked={filters.brands.includes(brand)} onChange={event => update('brand', event.target.checked ? [...filters.brands, brand] : filters.brands.filter(x => x !== brand))} /><span>{brand}</span></label>)}</div>
      <div className="listing-filter-group"><h3>Cửa hàng</h3>{m.shops.filter(s => s.status === 'approved').map(shop => <label className="listing-check" key={shop.id}><input type="checkbox" checked={filters.shops.includes(shop.id)} onChange={event => update('shop', event.target.checked ? [...filters.shops, shop.id] : filters.shops.filter(x => x !== shop.id))} /><span>{shop.name}</span></label>)}</div>
      <div className="listing-filter-group"><h3>Khoảng giá</h3><div className="listing-price-fields"><label>Giá từ<input type="number" min="0" step="10000" placeholder="0" value={filters.minPrice ?? ''} onChange={e => update('min', e.target.value)} /></label><label>Đến<input type="number" min="0" step="10000" placeholder="Không giới hạn" value={filters.maxPrice ?? ''} onChange={e => update('max', e.target.value)} /></label></div></div>
      <div className="listing-filter-group"><h3>Đánh giá tối thiểu</h3>{[0, 3, 4, 4.5].map(rating => <label className="listing-radio" key={rating}><input type="radio" name="rating" checked={filters.minRating === rating} onChange={() => update('rating', rating ? String(rating) : null)} /><span>{rating === 0 ? 'Tất cả' : `${rating} ★ trở lên`}</span></label>)}</div>
      <div className="listing-filter-group"><h3>Tình trạng</h3><label className="listing-check"><input type="checkbox" checked={filters.inStock} onChange={e => update('stock', e.target.checked ? '1' : null)} /><span>Chỉ hiện còn hàng</span></label></div>
      <button className="listing-clear-button" onClick={clear}>Xóa tất cả bộ lọc</button>
    </aside>
  </>;
}
