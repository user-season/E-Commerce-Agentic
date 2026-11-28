import { useState } from "react";
import { Link } from "react-router";
import { ChevronRight, PackageSearch, X } from "lucide-react";
import { ProductCard } from "../components/product/ProductCard";
import { FilterSidebar } from "../features/product-listing/components/FilterSidebar";
import { ListingToolbar } from "../features/product-listing/components/ListingToolbar";
import { ListingPagination } from "../features/product-listing/components/ListingPagination";
import { useProductListing } from "../features/product-listing/hooks/useProductListing";
import { ShopSearchResults } from "../features/shop-search/components/ShopSearchResults";
import { vnd } from "../data/store";
import { useErrorToast } from "../lib/toast";

export default function ProductListingPage() {
  const {
    filters,
    visibleProducts,
    page,
    totalPages,
    categories,
    categoryError,
    loading,
    error,
    refetch,
    update,
    updateCategory,
    updatePriceRange,
    updateSalesFloor,
    clear,
  } = useProductListing();
  useErrorToast(error, { id: "product-listing-error" });
  const [filterOpen, setFilterOpen] = useState(false);
  const items = visibleProducts;
  const activeCategories = filters.categories ?? [];
  const hasMinPrice = typeof filters.minPrice === "number";
  const hasMaxPrice = typeof filters.maxPrice === "number";
  const hasMinRating = typeof filters.minRating === "number" && filters.minRating > 0;
  const hasMinSold = typeof filters.minSold === "number" && filters.minSold > 0;

  const activeChips: Array<{ key: string; label: string; onRemove: () => void }> = [];
  if (filters.query?.trim()) {
    activeChips.push({
      key: "q",
      label: `Từ khóa: “${filters.query.trim()}”`,
      onRemove: () => update("q", null),
    });
  }
  activeCategories.forEach((cat) => {
    const resolved = categories.find((c) => c.id === cat || c.name === cat)?.name ?? cat;
    activeChips.push({
      key: `cat-${cat}`,
      label: `Danh mục: ${resolved}`,
      onRemove: () => updateCategory(null),
    });
  });
  if (hasMinPrice || hasMaxPrice) {
    const priceLabel =
      hasMinPrice && hasMaxPrice
        ? `${vnd(filters.minPrice!)} – ${vnd(filters.maxPrice!)}`
        : hasMinPrice
        ? `Từ ${vnd(filters.minPrice!)}`
        : `Đến ${vnd(filters.maxPrice!)}`;
    activeChips.push({
      key: "price",
      label: `Giá: ${priceLabel}`,
      onRemove: () => updatePriceRange(null, null),
    });
  }
  if (hasMinRating) {
    activeChips.push({
      key: "rating",
      label: `Từ ${filters.minRating} sao`,
      onRemove: () => update("min_rating", null),
    });
  }
  if (hasMinSold) {
    activeChips.push({
      key: "sold",
      label: `Đã bán ≥ ${filters.minSold}`,
      onRemove: () => updateSalesFloor(null),
    });
  }

  const goToPage = (next: number) => {
    update("page", String(next));
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const pageTitle = filters.query?.trim()
    ? `Kết quả cho “${filters.query.trim()}”`
    : activeCategories.length === 1
    ? categories.find((c) => c.id === activeCategories[0] || c.name === activeCategories[0])?.name ??
      activeCategories[0]
    : "Khám phá sản phẩm";

  return (
    <main className="listing-page">
      <div className="container listing-breadcrumb">
        <Link to="/">Trang chủ</Link>
        <ChevronRight size={14} aria-hidden="true" />
        <strong>Sản phẩm</strong>
      </div>

      <section className="container listing-intro">
        <div>
          <span className="listing-eyebrow">BỘ SƯU TẬP NAOH</span>
          <h1>{pageTitle}</h1>
          <p>Lọc nhanh theo danh mục, mức giá và đánh giá để chọn đúng sản phẩm ưng ý.</p>
        </div>
      </section>

      <div className="container listing-layout" id="products">
        <FilterSidebar
          filters={filters}
          categories={categories}
          categoryError={categoryError}
          update={(key, value) =>
            key === "category_id" ? updateCategory(value) : update(key, value)
          }
          updatePriceRange={updatePriceRange}
          updateSalesFloor={updateSalesFloor}
          clear={clear}
          mobileOpen={filterOpen}
          onClose={() => setFilterOpen(false)}
        />

        <div className="listing-content">
          <ShopSearchResults query={filters.query} />

          <ListingToolbar
            query={filters.query}
            sort={filters.sort}
            onSearch={(value) => update("q", value)}
            onSortChange={(value) => update("sort", value)}
            onOpenFilters={() => setFilterOpen(true)}
          />

          {activeChips.length > 0 && (
            <div className="listing-active-filters" aria-label="Bộ lọc đang áp dụng">
              {activeChips.map((chip) => (
                <button
                  key={chip.key}
                  type="button"
                  className="listing-filter-chip"
                  onClick={chip.onRemove}
                >
                  {chip.label}
                  <X size={13} aria-hidden="true" />
                </button>
              ))}
              <button type="button" className="listing-clear-inline" onClick={clear}>
                Xóa tất cả
              </button>
            </div>
          )}

          {loading ? (
            <div role="status">
              <p className="listing-loading-status">Đang tải sản phẩm...</p>
              <div className="listing-products" aria-hidden="true">
                {Array.from({ length: 6 }).map((_, index) => (
                  <div className="listing-skeleton-card" key={index}>
                    <div className="listing-skeleton-photo" />
                    <div className="listing-skeleton-body">
                      <div className="listing-skeleton-line short" />
                      <div className="listing-skeleton-line" />
                      <div className="listing-skeleton-line med" />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : error ? (
            <div className="listing-empty" role="alert">
              <p>{error}</p>
              <button type="button" onClick={refetch}>
                Thử lại
              </button>
            </div>
          ) : items.length ? (
            <div className="listing-products">
              {items.map((p) => (
                <ProductCard key={p.id} product={p} />
              ))}
            </div>
          ) : (
            <div className="listing-empty">
              <PackageSearch size={44} />
              <h2>Không tìm thấy sản phẩm phù hợp</h2>
              <p>Hãy thử điều chỉnh bộ lọc hoặc từ khóa tìm kiếm khác.</p>
              <button type="button" onClick={clear}>
                Xóa bộ lọc
              </button>
            </div>
          )}

          <ListingPagination page={page} pages={totalPages} onChange={goToPage} />
        </div>
      </div>
    </main>
  );
}
