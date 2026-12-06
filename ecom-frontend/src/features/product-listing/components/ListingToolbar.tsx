import { Search, SlidersHorizontal, X } from "lucide-react";
import { useEffect, useState } from "react";
import type { ProductSort } from "../types";

type Props = {
  query: string;
  sort: ProductSort;
  onSearch: (value: string) => void;
  onSortChange: (value: ProductSort) => void;
  onOpenFilters: () => void;
};

export function ListingToolbar({
  query,
  sort,
  onSearch,
  onSortChange,
  onOpenFilters,
}: Props) {
  const [input, setInput] = useState(query);
  useEffect(() => setInput(query), [query]);

  return (
    <div className="listing-toolbar">
      <div className="listing-search">
        <Search size={17} aria-hidden="true" />
        <form
          onSubmit={(event) => {
            event.preventDefault();
            onSearch(input);
          }}
        >
          <input
            aria-label="Tìm sản phẩm hoặc cửa hàng"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Tìm tên sản phẩm, cửa hàng..."
          />
          {input && (
            <button
              type="button"
              className="search-clear"
              aria-label="Xóa từ khóa"
              onClick={() => {
                setInput("");
                if (query) onSearch("");
              }}
            >
              <X size={14} />
            </button>
          )}
          <button type="submit">Tìm</button>
        </form>
      </div>

      <button type="button" className="listing-filter-toggle" onClick={onOpenFilters}>
        <SlidersHorizontal size={16} /> Bộ lọc
      </button>

      <label className="listing-sort">
        <span>Sắp xếp:</span>
        <select
          aria-label="Sắp xếp sản phẩm"
          value={sort}
          onChange={(event) => onSortChange(event.target.value as ProductSort)}
        >
          <option value="newest">Mới nhất</option>
          <option value="price-asc">Giá tăng dần</option>
          <option value="price-desc">Giá giảm dần</option>
        </select>
      </label>
    </div>
  );
}
