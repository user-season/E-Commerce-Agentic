import { useEffect, useState } from "react";
import { Link } from "react-router";
import { Star } from "lucide-react";
import { ApiError } from "../../lib/api";
import type { ReviewRead } from "../../lib/api/services/reviewsService";
import { Empty, PageHeading, Pill } from "../marketplace/components/WorkspaceLayout";
import { loadCustomerReviews, type ReviewCandidate } from "./reviewData";
import { toast } from "../../lib/toast";

function formatDateTime(value: string | null | undefined): string {
  if (!value) return "";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString("vi-VN");
}

function ReviewStars({ rating }: { rating: number }) {
  return (
    <span className="seller-review-stars" aria-label={`${rating} trên 5 sao`}>
      {[1, 2, 3, 4, 5].map((star) => (
        <Star
          key={star}
          size={14}
          fill={star <= rating ? "currentColor" : "none"}
          className={star <= rating ? "filled" : "empty"}
        />
      ))}
      <span className="seller-review-rating-text">{rating}/5</span>
    </span>
  );
}

export function CustomerReviewWorkspace() {
  const [data, setData] = useState<{
    reviews: ReviewRead[];
    candidates: ReviewCandidate[];
    warning: string | null;
  }>({ reviews: [], candidates: [], warning: null });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let ignore = false;
    setLoading(true);
    setError("");
    loadCustomerReviews()
      .then((result) => {
        if (!ignore) {
          setData(result);
          if (result.warning) {
            toast.warning(result.warning, { id: "customer-reviews-warning" });
          }
        }
      })
      .catch((cause: unknown) => {
        if (!ignore) {
          const message =
            cause instanceof ApiError
              ? cause.message
              : "Không thể tải đơn hàng và đánh giá.";
          setError(message);
          toast.error(message, { id: "customer-reviews-load-error" });
        }
      })
      .finally(() => {
        if (!ignore) setLoading(false);
      });
    return () => {
      ignore = true;
    };
  }, [revision]);

  return (
    <>
      <PageHeading
        title="Đánh giá của tôi"
        description="Để viết đánh giá cho sản phẩm đã mua, vui lòng vào trang chi tiết sản phẩm tương ứng. Mỗi dòng sản phẩm trong đơn đã nhận được đánh giá một lần."
        action={
          <button
            type="button"
            className="mini-link"
            disabled={loading}
            onClick={() => setRevision((value) => value + 1)}
          >
            {loading ? "Đang tải…" : "Tải lại dữ liệu"}
          </button>
        }
      />

      {loading && <p role="status">Đang tải đơn hàng và đánh giá…</p>}

      <section className="customer-review-section">
        <h3>Sản phẩm đã mua chờ đánh giá ({data.candidates.length})</h3>
        {!loading && !error && !data.candidates.length ? (
          <Empty
            title="Không có sản phẩm chờ đánh giá"
            detail="Khi đơn hàng chuyển sang trạng thái Đã giao, bạn có thể vào trang chi tiết sản phẩm để gửi đánh giá."
          />
        ) : (
          <div className="workspace-stack">
            {data.candidates.map((item) => (
              <article className="workspace-card workspace-row" key={item.id}>
                <div>
                  <strong>
                    <Link to={`/products/${item.productId}?tab=reviews&orderItemId=${item.id}`}>
                      {item.productName}
                    </Link>
                  </strong>
                  <p>
                    Gian hàng: {item.shopName} · Đơn #{item.orderNumber} · SKU:{" "}
                    <code>{item.sku}</code>
                  </p>
                </div>
                <Link
                  className="btn btn-dark"
                  to={`/products/${item.productId}?tab=reviews&orderItemId=${item.id}`}
                >
                  Đánh giá tại trang sản phẩm →
                </Link>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="customer-review-section">
        <h3>Đánh giá đã gửi ({data.reviews.length})</h3>
        {!loading && !error && !data.reviews.length ? (
          <div className="workspace-card">
            <p>Bạn chưa gửi đánh giá nào.</p>
          </div>
        ) : (
          <div className="workspace-stack">
            {data.reviews.map((review) => (
              <article className="workspace-card seller-review-card" key={review.id}>
                <div className="workspace-row seller-review-head">
                  <div>
                    <Link
                      className="seller-review-product-link"
                      to={`/products/${review.product_id}?tab=reviews`}
                    >
                      {review.product_name || "Xem sản phẩm"}
                    </Link>
                    <p className="seller-review-meta">
                      {review.order_number && (
                        <>
                          Mã đơn: <code>{review.order_number}</code> ·{" "}
                        </>
                      )}
                      {review.sku && (
                        <>
                          SKU: <code>{review.sku}</code> ·{" "}
                        </>
                      )}
                      {formatDateTime(review.created_at)}
                    </p>
                  </div>
                  <div className="seller-review-badges">
                    <ReviewStars rating={review.rating} />
                    {review.status && review.status !== "visible" && (
                      <Pill status={review.status} />
                    )}
                  </div>
                </div>

                <p className="seller-review-comment">
                  {review.comment || "Không có nhận xét chi tiết."}
                </p>

                {review.seller_reply && (
                  <div className="seller-reply-box">
                    <div className="seller-reply-box-head">
                      <strong>Phản hồi của gian hàng</strong>
                      {review.seller_replied_at && (
                        <small>{formatDateTime(review.seller_replied_at)}</small>
                      )}
                    </div>
                    <p>{review.seller_reply}</p>
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    </>
  );
}
