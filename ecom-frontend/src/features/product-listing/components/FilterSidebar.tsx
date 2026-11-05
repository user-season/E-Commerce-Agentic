import { X } from "lucide-react";
import type { ProductFilters } from "../types";
import type { CategoryRead } from "../../../lib/api/services/catalogService";

type Props = {
  filters: ProductFilters;
  categories: CategoryRead[];
  categoryError?: string | null;
  update: (key: string, value: string | string[] | null) => void;
  clear: () => void;
  mobileOpen: boolean;
  onClose: () => void;
};
export function FilterSidebar({
  filters,
  categories,
  categoryError,
  update,
  clear,
  mobileOpen,
  onClose,
}: Props) {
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
