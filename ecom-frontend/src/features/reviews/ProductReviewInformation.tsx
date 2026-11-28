import { useState } from "react";
import { CheckCircle2, Star } from "lucide-react";
import { vnd, type Product } from "../../data/store";
import type { PublicProductDetail } from "../../lib/api/services/catalogService";
import {
  formatAttributePairs,
  formatDateVi,
  formatVariantLabel,
} from "../product-detail/utils/formatAttributes";
import { ProductReviewComposer } from "./ProductReviewComposer";
import type { useProductReviews } from "./useProductReviews";
import { useErrorToast } from "../../lib/toast";

export type ProductInfoTab = "description" | "specifications" | "reviews";

type Props = {
  product: Product;
  detail?: PublicProductDetail;
  shopName: string;
  reviewState: ReturnType<typeof useProductReviews>;
  selectedVariantId?: string;
  onSelectVariant?: (variantId: string) => void;
  activeTab?: ProductInfoTab;
  onTabChange?: (tab: ProductInfoTab) => void;
  isAuthenticated?: boolean;
  authLoading?: boolean;
  initialOrderItemId?: string;
  onReviewSubmitted?: () => void;
};

function StarRow({ rating, size = 14 }: { rating: number; size?: number }) {
  const rounded = Math.round(rating);
  return (
    <span className="detail-star-row" aria-label={`${rating} trên 5 sao`}>
      {[1, 2, 3, 4, 5].map((star) => (
        <Star
          key={star}
          size={size}
          fill={star <= rounded ? "currentColor" : "none"}
          className={star <= rounded ? "filled" : "empty"}
        />
      ))}
    </span>
  );
}

export function ProductReviewInformation({
  product,
  detail,
  shopName,
  reviewState,
  selectedVariantId,
  onSelectVariant,
  activeTab,
  onTabChange,
  isAuthenticated = false,
  authLoading = false,
  initialOrderItemId,
  onReviewSubmitted,
}: Props) {
  const [internalTab, setInternalTab] = useState<ProductInfoTab>("description");
  useErrorToast(reviewState.error, { id: "product-reviews-load-error" });
  const tab = activeTab ?? internalTab;
  const setTab = (next: ProductInfoTab) => {
    if (onTabChange) onTabChange(next);
    else setInternalTab(next);
  };

  const pages = Math.max(1, reviewState.totalPages);
  const currentPage = Math.min(reviewState.page, pages);
  const apiVariants = detail?.variants ?? [];
  const activeVariant =
    apiVariants.find((v) => v.id === selectedVariantId) ??
    detail?.selected_variant ??
    apiVariants[0];
  const activeAttributePairs = formatAttributePairs(activeVariant?.attributes);
  const categoryTrail = detail?.category_path?.length
    ? detail.category_path.join(" › ")
    : product.category;
  const minPrice = Number(detail?.min_price ?? product.price);
  const maxPrice = Number(detail?.max_price ?? minPrice);
  const priceLabel =
    Number.isFinite(maxPrice) && maxPrice > minPrice
      ? `${vnd(minPrice)} – ${vnd(maxPrice)}`
      : vnd(minPrice);
  const totalStock =
    detail?.total_stock ??
    product.variants.reduce((sum, item) => sum + Math.max(0, item.stock), 0);
  const soldCount = detail?.sold_count ?? 0;

  const specRows: Array<{ label: string; value: string }> = [
    { label: "Danh mục", value: categoryTrail },
    { label: "Thương hiệu", value: detail?.brand_name || "Đang cập nhật" },
    { label: "Gian hàng cung cấp", value: shopName },
    { label: "Mã định danh (Slug)", value: product.slug },
    ...(activeVariant ? [{ label: "Mã SKU đang chọn", value: activeVariant.sku }] : []),
    ...activeAttributePairs.map((pair) => ({ label: pair.label, value: pair.value })),
    { label: "Khoảng giá", value: priceLabel },
    { label: "Số phiên bản", value: `${product.variants.length} phiên bản` },
    { label: "Tổng tồn kho khả dụng", value: `${totalStock} sản phẩm` },
    { label: "Đã bán", value: `${soldCount.toLocaleString("vi-VN")} sản phẩm` },
    { label: "Ngày mở bán", value: formatDateVi(detail?.published_at ?? detail?.created_at ?? product.createdAt) },
  ];

  const breakdown = reviewState.ratingBreakdown ?? {};

  return (
    <section className="detail-info" aria-label="Thông tin sản phẩm">
      <div className="detail-tabs" role="tablist">
        {(
          [
            ["description", "Mô tả chi tiết"],
            ["specifications", `Thông số & Phiên bản (${product.variants.length})`],
            ["reviews", `Đánh giá khách hàng (${reviewState.count})`],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            className={tab === id ? "active" : ""}
            onClick={() => setTab(id)}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "description" && (
        <div className="detail-prose">
          <h2>Mô tả sản phẩm</h2>
          <p className="detail-description-body">
            {product.description || "Sản phẩm chưa có mô tả chi tiết từ gian hàng."}
          </p>

          <div className="detail-highlights-box">
            <h3>Thông tin tổng quan</h3>
            <ul className="detail-highlights-grid">
              <li>
                <span>Danh mục:</span> <strong>{categoryTrail}</strong>
              </li>
              <li>
                <span>Thương hiệu:</span> <strong>{detail?.brand_name || "Đang cập nhật"}</strong>
              </li>
              <li>
                <span>Tình trạng kho:</span>{" "}
                <strong>
                  {totalStock > 0
                    ? `Còn ${totalStock} sản phẩm (${product.variants.length} phiên bản)`
                    : "Tạm hết hàng"}
                </strong>
              </li>
              <li>
                <span>Lượt mua thành công:</span>{" "}
                <strong>{soldCount.toLocaleString("vi-VN")} sản phẩm</strong>
              </li>
              <li>
                <span>Ngày phát hành:</span>{" "}
                <strong>{formatDateVi(detail?.published_at ?? detail?.created_at ?? product.createdAt)}</strong>
              </li>
              <li>
                <span>Đơn vị bán:</span> <strong>{shopName}</strong>
              </li>
            </ul>
          </div>
        </div>
      )}

      {tab === "specifications" && (
        <div className="detail-prose">
          <h2>Thông số sản phẩm</h2>
          <dl className="detail-specs">
            {specRows.map((row) => (
              <div key={`${row.label}-${row.value}`}>
                <dt>{row.label}</dt>
                <dd>{row.value}</dd>
              </div>
            ))}
          </dl>

          {apiVariants.length > 0 && (
            <div className="detail-variants-table-wrap">
              <h3>Bảng so sánh các phiên bản / SKU</h3>
              <div className="detail-table-scroll">
                <table className="detail-variants-table">
                  <thead>
                    <tr>
                      <th>Mã SKU</th>
                      <th>Thuộc tính phiên bản</th>
                      <th>Giá bán</th>
                      <th>Tồn kho</th>
                      {onSelectVariant && <th style={{ textAlign: "right" }}>Lựa chọn</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {apiVariants.map((variant) => {
                      const isSelected = activeVariant?.id === variant.id;
                      const outOfStock = variant.available_quantity <= 0;
                      return (
                        <tr key={variant.id} className={isSelected ? "is-selected" : ""}>
                          <td>
                            <code>{variant.sku}</code>
                          </td>
                          <td>{formatVariantLabel(variant.attributes, variant.sku)}</td>
                          <td>
                            <strong>{vnd(Number(variant.price))}</strong>
                          </td>
                          <td>
                            <span className={`detail-table-stock ${outOfStock ? "out" : "in"}`}>
                              {outOfStock ? "Hết hàng" : `Còn ${variant.available_quantity}`}
                            </span>
                          </td>
                          {onSelectVariant && (
                            <td style={{ textAlign: "right" }}>
                              <button
                                type="button"
                                className={`detail-select-sku-btn ${isSelected ? "selected" : ""}`}
                                disabled={outOfStock || isSelected}
                                onClick={() => onSelectVariant(variant.id)}
                              >
                                {isSelected ? "Đang chọn" : outOfStock ? "Hết hàng" : "Chọn"}
                              </button>
                            </td>
                          )}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === "reviews" && (
        <div className="detail-prose">
          <h2>Đánh giá khách hàng</h2>
          <ProductReviewComposer
            productId={String(product.id)}
            isAuthenticated={isAuthenticated}
            authLoading={authLoading}
            initialOrderItemId={initialOrderItemId}
            onReviewSubmitted={onReviewSubmitted ?? reviewState.refetch}
          />
          {reviewState.loading ? (
            <p role="status">Đang tải đánh giá…</p>
          ) : reviewState.error ? (
            <div className="detail-review-error" role="alert">
              <p>{reviewState.error}</p>
              <button type="button" onClick={reviewState.refetch}>
                Thử lại
              </button>
            </div>
          ) : reviewState.count === 0 ? (
            <div className="detail-review-empty">
              <strong>Chưa có đánh giá nào cho sản phẩm này</strong>
              <p>Đánh giá chỉ được ghi nhận từ khách hàng đã nhận hàng thành công.</p>
            </div>
          ) : (
            <>
              <div className="detail-review-summary">
                <div className="detail-review-score">
                  <strong>{reviewState.rating.toFixed(1)}</strong>
                  <span className="detail-review-outof">/ 5</span>
                  <StarRow rating={reviewState.rating} size={18} />
                  <small>{reviewState.count} đánh giá đã xác thực</small>
                </div>

                <div className="detail-review-bars" aria-label="Phân bố số sao">
                  {[5, 4, 3, 2, 1].map((star) => {
                    const starCount = breakdown[String(star)] ?? 0;
                    const pct = reviewState.count > 0 ? Math.round((starCount / reviewState.count) * 100) : 0;
                    return (
                      <div className="detail-review-bar-row" key={star}>
                        <span className="detail-review-bar-label">{star} sao</span>
                        <div className="detail-review-bar-track">
                          <div className="detail-review-bar-fill" style={{ width: `${pct}%` }} />
                        </div>
                        <span className="detail-review-bar-count">{starCount}</span>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="detail-review-list">
                {reviewState.reviews.map((review, index) => (
                  <article
                    className="detail-review-item"
                    key={review.id ?? `${review.created_at}-${index}`}
                  >
                    <div className="detail-review-item-head">
                      <div className="detail-review-author">
                        <CheckCircle2 size={15} />
                        <strong>Người mua đã nhận hàng</strong>
                        <StarRow rating={review.rating} size={13} />
                      </div>
                      <time className="detail-review-date">{formatDateVi(review.created_at)}</time>
                    </div>
                    <p>{review.comment || "Khách hàng không để lại nhận xét chi tiết."}</p>
                    {review.seller_reply && (
                      <div className="detail-review-seller-reply">
                        <div className="detail-review-seller-reply-head">
                          <strong>Phản hồi từ {shopName}</strong>
                          {review.seller_replied_at && (
                            <time>{formatDateVi(review.seller_replied_at)}</time>
                          )}
                        </div>
                        <p>{review.seller_reply}</p>
                      </div>
                    )}
                  </article>
                ))}
              </div>

              {pages > 1 && (
                <nav className="detail-review-pagination" aria-label="Phân trang đánh giá">
                  <button
                    type="button"
                    disabled={currentPage === 1}
                    onClick={() => reviewState.setPage(currentPage - 1)}
                  >
                    ← Trang trước
                  </button>
                  <span>
                    Trang {currentPage} / {pages}
                  </span>
                  <button
                    type="button"
                    disabled={currentPage === pages}
                    onClick={() => reviewState.setPage(currentPage + 1)}
                  >
                    Trang sau →
                  </button>
                </nav>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}
