import { useState } from "react";
import { Link } from "react-router";
import { PackageSearch } from "lucide-react";
import { ProductCard } from "../components/product/ProductCard";
import { FilterSidebar } from "../features/product-listing/components/FilterSidebar";
import { ListingToolbar } from "../features/product-listing/components/ListingToolbar";
import { ListingPagination } from "../features/product-listing/components/ListingPagination";
import { useProductListing } from "../features/product-listing/hooks/useProductListing";
import { ShopSearchResults } from "../features/shop-search/components/ShopSearchResults";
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
  const [filterOpen, setFilterOpen] = useState(false);
  const items = visibleProducts;
  const goToPage = (next: number) => {
    update("page", String(next));
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  return (
    <main className="listing-page">
      <div className="container listing-breadcrumb">
        <Link to="/">Trang chủ</Link>
        <span>/</span>
        <strong>Sản phẩm</strong>
      </div>
      {/* <section className="container listing-intro">
        <span className="listing-eyebrow">BỘ SƯU TẬP NAOH</span>
        <h1>Khám phá sản phẩm</h1>
        <p>Những lựa chọn công nghệ và phong cách sống dành riêng cho bạn.</p>
      </section> */}
      <div className="container listing-layout" id="products">
        <FilterSidebar
          filters={filters}
          categories={categories}
          categoryError={categoryError}
          update={(key, value) => key === "category_id" ? updateCategory(value) : update(key, value)}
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
          {loading ? (
            <div className="listing-empty" role="status"><p>Đang tải sản phẩm...</p></div>
          ) : error ? (
            <div className="listing-empty" role="alert"><p>{error}</p><button type="button" onClick={refetch}>Thử lại</button></div>
          ) : items.length ? (
            <div className="listing-products">
              {items.map((p) => (
                <ProductCard key={p.id} product={p} />
              ))}
            </div>
          ) : (
            <div className="listing-empty">
              <PackageSearch size={48} />
              <h2>Không tìm thấy sản phẩm phù hợp</h2>
              <p>Hãy thử điều chỉnh bộ lọc hoặc tìm kiếm khác.</p>
              <button onClick={clear}>Xóa bộ lọc</button>
            </div>
          )}
          <ListingPagination
            page={page}
            pages={totalPages}
            onChange={goToPage}
          />
        </div>
      </div>
    </main>
  );
}
