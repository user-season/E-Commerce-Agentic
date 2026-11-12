import { X } from "lucide-react";
import { useEffect, useState } from "react";
import type { ProductFilters } from "../types";
import type { CategoryRead } from "../../../lib/api/services/catalogService";

type Props = {
  filters: ProductFilters;
  categories: CategoryRead[];
  categoryError?: string | null;
  update: (key: string, value: string | string[] | null) => void;
  updatePriceRange: (min: string | null, max: string | null) => void;
  updateSalesFloor: (minSold: string | null) => void;
  clear: () => void;
  mobileOpen: boolean;
  onClose: () => void;
};
export function FilterSidebar({
  filters,
  categories,
  categoryError,
  update,
  updatePriceRange,
  updateSalesFloor,
  clear,
  mobileOpen,
  onClose,
}: Props) {
  const [minPriceInput, setMinPriceInput] = useState(filters.minPrice?.toString() ?? "");
  const [maxPriceInput, setMaxPriceInput] = useState(filters.maxPrice?.toString() ?? "");
  const [priceError, setPriceError] = useState<string | null>(null);
  const [minSoldInput, setMinSoldInput] = useState(filters.minSold?.toString() ?? "");
  useEffect(() => {
    setMinPriceInput(filters.minPrice?.toString() ?? "");
    setMaxPriceInput(filters.maxPrice?.toString() ?? "");
  }, [filters.minPrice, filters.maxPrice]);
  useEffect(() => {
    setMinSoldInput(filters.minSold?.toString() ?? "");
  }, [filters.minSold]);
  const selectedCategoryIds = new Set(
    filters.categories.map(
      (name) => categories.find((item) => item.name === name)?.id ?? name,
    ),
  );
  return (
    <>
      {mobileOpen && (
        <button
          className="listing-filter-backdrop"
          onClick={onClose}
          aria-label="Đóng bộ lọc"
        />
      )}
      <aside
        className={`listing-sidebar ${mobileOpen ? "is-open" : ""}`}
        aria-label="Bộ lọc sản phẩm"
      >
        <div className="listing-sidebar-heading">
          <h2>Bộ lọc</h2>
          <button
            className="listing-close-mobile"
            aria-label="Đóng"
            onClick={onClose}
          >
            <X size={21} />
          </button>
        </div>
        <div className="listing-filter-group">
          <h3>Khoảng giá (₫)</h3>
          <form
            className="listing-price-fields"
            onSubmit={(event) => {
              event.preventDefault();
              const min = minPriceInput.trim() === "" ? null : Number(minPriceInput);
              const max = maxPriceInput.trim() === "" ? null : Number(maxPriceInput);
              if ((min !== null && (!Number.isFinite(min) || min < 0)) || (max !== null && (!Number.isFinite(max) || max < 0))) {
                setPriceError("Vui lòng nhập giá trị không âm hợp lệ.");
                return;
              }
              if (min !== null && max !== null && min > max) {
                setPriceError("Giá tối thiểu không được lớn hơn giá tối đa.");
                return;
              }
              setPriceError(null);
              updatePriceRange(min === null ? null : String(min), max === null ? null : String(max));
            }}
          >
            <label>
              Từ giá
              <input
                aria-label="Giá tối thiểu"
                type="number"
                min="0"
                step="any"
                value={minPriceInput}
                onChange={(event) => setMinPriceInput(event.target.value)}
                placeholder="Tối thiểu"
              />
            </label>
            <label>
              Đến giá
              <input
                aria-label="Giá tối đa"
                type="number"
                min="0"
                step="any"
                value={maxPriceInput}
                onChange={(event) => setMaxPriceInput(event.target.value)}
                placeholder="Tối đa"
              />
            </label>
            {priceError && <p role="alert">{priceError}</p>}
            <button type="submit" className="listing-clear-button">Áp dụng giá</button>
          </form>
        </div>
        <div className="listing-filter-group">
          <h3>Đánh giá</h3>
          {[4, 3, 2, 1].map((rating) => (
            <label className="listing-check" key={rating}>
              <input
                type="radio"
                name="product-min-rating"
                checked={filters.minRating === rating}
                onChange={() => update("min_rating", String(rating))}
              />
              <span>Từ {rating} sao</span>
            </label>
          ))}
          <label className="listing-check">
            <input
              type="radio"
              name="product-min-rating"
              checked={filters.minRating === 0}
              onChange={() => update("min_rating", null)}
            />
            <span>Tất cả đánh giá</span>
          </label>
        </div>
        <div className="listing-filter-group">
          <h3>Lượt bán</h3>
          <label className="listing-price-fields">
            Tối thiểu
            <input
              aria-label="Lượt bán tối thiểu"
              type="number"
              min="0"
              step="1"
              value={minSoldInput}
              onChange={(event) => setMinSoldInput(event.target.value)}
              onBlur={() => updateSalesFloor(minSoldInput.trim() === "" ? null : String(Math.max(0, Math.floor(Number(minSoldInput) || 0))))}
              placeholder="Số lượng đã bán"
            />
          </label>
        </div>
        <div className="listing-filter-group">
          <h3>Danh mục</h3>
          {categoryError && <p role="alert">{categoryError}</p>}
          {categories.map((category) => (
            <label className="listing-check" key={category.id}>
              <input
                type="radio"
                name="product-category"
                checked={selectedCategoryIds.has(category.id)}
                onChange={() => update("category_id", category.id)}
              />
              <span>{category.name}</span>
            </label>
          ))}
        </div>
        <button className="listing-clear-button" onClick={clear}>
          Xóa tất cả bộ lọc
        </button>
      </aside>
    </>
  );
}
