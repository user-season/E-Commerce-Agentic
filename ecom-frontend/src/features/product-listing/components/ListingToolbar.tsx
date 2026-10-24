import { SlidersHorizontal, Search } from 'lucide-react';
import { useEffect, useState } from 'react';
import type { ProductSort } from '../types';

type Props = { count: number; query: string; sort: ProductSort; onSearch: (value: string) => void; onSort: (value: ProductSort) => void; onOpenFilters: () => void };
export function ListingToolbar({count,query,sort,onSearch,onSort,onOpenFilters}:Props) {
  const [input,setInput] = useState(query);
  useEffect(()=>setInput(query),[query]);
  return <div className="listing-toolbar">
    <div className="listing-search"><Search size={18}/><form onSubmit={event=>{event.preventDefault();onSearch(input)}}><input aria-label="Tìm trong danh sách sản phẩm" value={input} onChange={event=>setInput(event.target.value)} placeholder="Tìm sản phẩm, thương hiệu..."/><button type="submit">Tìm</button></form></div>
    <span className="listing-result-count">{count} sản phẩm</span>
    <button className="listing-filter-toggle" onClick={onOpenFilters}><SlidersHorizontal size={18}/> Bộ lọc</button>
    <label className="listing-sort">Sắp xếp <select value={sort} onChange={event=>onSort(event.target.value as ProductSort)}><option value="featured">Mặc định</option><option value="price-asc">Giá tăng dần</option><option value="price-desc">Giá giảm dần</option><option value="rating">Đánh giá cao</option><option value="newest">Mới nhất (demo)</option></select></label>
  </div>;
}
