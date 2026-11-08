import { useState } from "react";
import { Link } from "react-router";
import type { Product } from "../../data/store";
import type { useProductReviews } from "./useProductReviews";

type Tab = "description" | "specifications" | "reviews";

export function ProductReviewInformation({ product, shopName, reviewState }: {
  product: Product; shopName: string; reviewState: ReturnType<typeof useProductReviews>;
}) {
  const [tab, setTab] = useState<Tab>("description");
  const [page, setPage] = useState(1);
  const pages = Math.max(1, Math.ceil(reviewState.count / 10));
  const currentPage = Math.min(page, pages);
  return <section className="detail-info" aria-label="Thông tin sản phẩm">
    <div className="detail-tabs" role="tablist">{([["description", "Mô tả"], ["specifications", "Thông số"], ["reviews", "Đánh giá"]] as const).map(([id, label]) => <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? "active" : ""} onClick={() => setTab(id)}>{label}</button>)}</div>
    {tab === "description" && <div className="detail-prose"><h2>Chi tiết sản phẩm</h2><p>{product.description || "Chưa có mô tả."}</p></div>}
    {tab === "specifications" && <div className="detail-prose"><h2>Thông số sản phẩm</h2>{product.variants.map((variant) => <p key={variant.id}>{variant.label}</p>)}</div>}
    {tab === "reviews" && <div className="detail-prose"><h2>Đánh giá khách hàng</h2>
      {reviewState.loading ? <p role="status">Đang tải đánh giá…</p> : reviewState.error ? <div role="alert"><p>{reviewState.error}</p><button onClick={reviewState.refetch}>Thử lại</button></div> : reviewState.count === 0 ? <p>Chưa có đánh giá nào.</p> : <>
        <p>{reviewState.rating}/5 · {reviewState.count} đánh giá từ người mua đã nhận hàng</p>
        {reviewState.reviews.slice((currentPage - 1) * 10, currentPage * 10).map((review) => <article className="detail-review-item" key={review.id}><strong>Người mua đã nhận hàng · {review.rating}/5 sao</strong><p>{review.comment || "Không có nhận xét"}</p></article>)}
        {pages > 1 && <nav aria-label="Phân trang đánh giá"><button disabled={currentPage === 1} onClick={() => setPage(currentPage - 1)}>Trước</button><span> {currentPage}/{pages} </span><button disabled={currentPage === pages} onClick={() => setPage(currentPage + 1)}>Tiếp</button></nav>}
      </>}
    </div>}
    <div className="detail-seller"><Link to={`/shops/${product.sellerId}`}>Cửa hàng: {shopName}</Link></div>
  </section>;
}
