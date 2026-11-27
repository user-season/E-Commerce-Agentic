import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router";
import { CheckCircle2, Star } from "lucide-react";
import { ApiError } from "../../lib/api/errors";
import {
  listMyReviews,
  listReviewCandidates,
  writeReview,
  type ReviewCandidate,
  type ReviewRead,
} from "../../lib/api/services/reviewsService";

const RATING_LABELS: Record<number, string> = {
  1: "Rất tệ",
  2: "Chưa hài lòng",
  3: "Bình thường",
  4: "Hài lòng",
  5: "Rất hài lòng",
};

type Props = {
  productId: string;
  isAuthenticated: boolean;
  authLoading?: boolean;
  initialOrderItemId?: string;
  onReviewSubmitted?: () => void;
};

export function ProductReviewComposer({
  productId,
  isAuthenticated,
  authLoading = false,
  initialOrderItemId,
  onReviewSubmitted,
}: Props) {
  const [candidates, setCandidates] = useState<ReviewCandidate[]>([]);
  const [myReviews, setMyReviews] = useState<ReviewRead[]>([]);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [revision, setRevision] = useState(0);

  const [selectedOrderItemId, setSelectedOrderItemId] = useState("");
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [submitSuccess, setSubmitSuccess] = useState("");

  useEffect(() => {
    if (!isAuthenticated || !productId) {
      setCandidates([]);
      setMyReviews([]);
      setLoading(false);
      setLoadError(null);
      return;
    }
    let ignore = false;
    setLoading(true);
    setLoadError(null);
    Promise.all([
      listReviewCandidates(1, 100, productId),
      listMyReviews(productId),
    ])
      .then(([candidatePage, reviews]) => {
        if (ignore) return;
        const reviewedIds = new Set(reviews.map((item) => item.order_item_id));
        const eligible = candidatePage.items.filter(
          (item) => !reviewedIds.has(item.id),
        );
        setCandidates(eligible);
        setMyReviews(reviews);
        setSelectedOrderItemId((current) => {
          if (
            initialOrderItemId &&
            eligible.some((item) => item.id === initialOrderItemId)
          ) {
            return initialOrderItemId;
          }
          if (current && eligible.some((item) => item.id === current)) {
            return current;
          }
          return eligible[0]?.id ?? "";
        });
      })
      .catch((cause: unknown) => {
        if (!ignore) {
          setLoadError(
            cause instanceof ApiError
              ? cause.message
              : "Không thể kiểm tra trạng thái mua hàng cho sản phẩm này.",
          );
        }
      })
      .finally(() => {
        if (!ignore) setLoading(false);
      });
    return () => {
      ignore = true;
    };
  }, [isAuthenticated, productId, initialOrderItemId, revision]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (submitting || loading) return;
    const targetId = selectedOrderItemId || candidates[0]?.id || "";
    if (!targetId || !candidates.some((item) => item.id === targetId)) return;

    setSubmitting(true);
    setSubmitError("");
    setSubmitSuccess("");
    try {
      const saved = await writeReview({
        order_item_id: targetId,
        rating,
        comment: comment.trim() || undefined,
      });
      setMyReviews((current) => [saved, ...current]);
      setCandidates((current) =>
        current.filter((item) => item.id !== saved.order_item_id),
      );
      setComment("");
      setRating(5);
      setSubmitSuccess("Cảm ơn bạn! Đánh giá của bạn đã được ghi nhận.");
      setRevision((value) => value + 1);
      onReviewSubmitted?.();
    } catch (cause: unknown) {
      setSubmitError(
        cause instanceof ApiError
          ? cause.message
          : "Không thể gửi đánh giá. Vui lòng thử lại.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  if (authLoading) {
    return null;
  }

  if (!isAuthenticated) {
    return (
      <div className="detail-review-callout">
        <p>
          Bạn đã mua và nhận sản phẩm này?{" "}
          <Link to="/auth/login">Đăng nhập</Link> để gửi đánh giá trực tiếp tại
          trang sản phẩm.
        </p>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="detail-review-callout" role="status">
        <p>Đang kiểm tra đơn hàng đã nhận cho sản phẩm này…</p>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="detail-review-callout is-error" role="alert">
        <p>{loadError}</p>
        <button
          type="button"
          onClick={() => setRevision((value) => value + 1)}
        >
          Thử lại
        </button>
      </div>
    );
  }

  if (candidates.length > 0) {
    const activeCandidate =
      candidates.find((item) => item.id === selectedOrderItemId) ??
      candidates[0];
    return (
      <form
        className="detail-review-composer"
        onSubmit={(event) => void handleSubmit(event)}
      >
        <div className="detail-review-composer-head">
          <div>
            <h3>Viết đánh giá của bạn</h3>
            <p>
              Bạn đã nhận sản phẩm này. Chia sẻ trải nghiệm để hỗ trợ người mua
              khác.
            </p>
          </div>
          {candidates.length === 1 && activeCandidate && (
            <span className="detail-review-order-chip">
              Đơn #{activeCandidate.order_number} · SKU: {activeCandidate.sku}
            </span>
          )}
        </div>

        {submitSuccess && (
          <p role="status" className="detail-review-feedback is-success">
            {submitSuccess}
          </p>
        )}
        {submitError && (
          <p role="alert" className="detail-review-feedback is-error">
            {submitError}
          </p>
        )}

        {candidates.length > 1 && (
          <label className="detail-review-field">
            <span>Chọn dòng sản phẩm đã nhận</span>
            <select
              aria-label="Chọn dòng sản phẩm đã nhận"
              value={selectedOrderItemId}
              disabled={submitting}
              onChange={(event) => setSelectedOrderItemId(event.target.value)}
            >
              {candidates.map((item) => (
                <option key={item.id} value={item.id}>
                  Đơn #{item.order_number} · SKU: {item.sku} ({item.shop_name})
                </option>
              ))}
            </select>
          </label>
        )}

        <div className="detail-review-field">
          <span>Mức độ hài lòng</span>
          <div
            className="detail-star-picker"
            role="radiogroup"
            aria-label="Chọn số sao đánh giá"
          >
            {[1, 2, 3, 4, 5].map((star) => (
              <button
                key={star}
                type="button"
                role="radio"
                aria-checked={rating === star}
                aria-label={`${star} sao - ${RATING_LABELS[star]}`}
                className={`detail-star-btn ${star <= rating ? "active" : ""}`}
                disabled={submitting}
                onClick={() => setRating(star)}
              >
                <Star
                  size={20}
                  fill={star <= rating ? "currentColor" : "none"}
                />
              </button>
            ))}
            <span className="detail-star-picker-label">
              {rating}/5 · {RATING_LABELS[rating]}
            </span>
          </div>
        </div>

        <label className="detail-review-field">
          <span>Nhận xét chi tiết (không bắt buộc)</span>
          <textarea
            aria-label="Nhận xét sản phẩm"
            rows={3}
            maxLength={2000}
            disabled={submitting}
            placeholder="Chất lượng sản phẩm, đóng gói, thời gian giao hàng..."
            value={comment}
            onChange={(event) => setComment(event.target.value)}
          />
        </label>

        <div className="detail-review-composer-actions">
          <button
            type="submit"
            className="btn btn-dark"
            disabled={submitting || !activeCandidate}
          >
            {submitting ? "Đang gửi đánh giá…" : "Gửi đánh giá"}
          </button>
        </div>
      </form>
    );
  }

  if (myReviews.length > 0) {
    return (
      <div className="detail-review-callout is-done">
        <div className="detail-review-done-head">
          <CheckCircle2 size={16} />
          <strong>Bạn đã đánh giá sản phẩm này</strong>
        </div>
        {submitSuccess && (
          <p role="status" className="detail-review-feedback is-success">
            {submitSuccess}
          </p>
        )}
        <p>
          Cảm ơn bạn đã chia sẻ đánh giá. Bạn có thể xem lại tất cả đánh giá tại{" "}
          <Link to="/account/reviews">Đánh giá của tôi</Link>.
        </p>
      </div>
    );
  }

  return (
    <div className="detail-review-callout">
      <p>
        Chỉ khách hàng đã mua và xác nhận nhận sản phẩm này mới có thể viết đánh
        giá.{" "}
        <Link to="/account/orders">Xem đơn hàng của tôi</Link>
      </p>
    </div>
  );
}
