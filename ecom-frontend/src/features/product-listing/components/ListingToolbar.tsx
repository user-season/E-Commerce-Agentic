import { SlidersHorizontal, Search } from "lucide-react";
import { useEffect, useState } from "react";
type Props = {
  count: number;
  query: string;
  onSearch: (value: string) => void;
  onOpenFilters: () => void;
};
export function ListingToolbar({
  count,
  query,
  onSearch,
  onOpenFilters,
}: Props) {
  const [input, setInput] = useState(query);
  useEffect(() => setInput(query), [query]);
  return (
    <div className="listing-toolbar">
      <div className="listing-search">
        <Search size={18} />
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
          <button type="submit">Tìm</button>
        </form>
      </div>
      <span className="listing-result-count">{count} sản phẩm</span>
      <button className="listing-filter-toggle" onClick={onOpenFilters}>
        <SlidersHorizontal size={18} /> Bộ lọc
      </button>
      <span className="listing-sort" aria-label="Thứ tự sản phẩm">
        Sắp xếp: mới nhất trước
      </span>
    </div>
  );
}
