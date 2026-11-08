import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router";
import { ApiError } from "../../lib/api";
import { writeReview, type ReviewRead } from "../../lib/api/services/reviewsService";
import { Field, PageHeading } from "../marketplace/components/WorkspaceLayout";
import { loadCustomerReviews, type ReviewCandidate } from "./reviewData";

export function CustomerReviewWorkspace() {
  const [data, setData] = useState<{ reviews: ReviewRead[]; candidates: ReviewCandidate[]; warning: string | null }>({ reviews: [], candidates: [], warning: null });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const [itemId, setItemId] = useState("");
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const [saving, setSaving] = useState(false);
  const [success, setSuccess] = useState("");

  useEffect(() => {
    let ignore = false;
    setLoading(true);
    setError("");
    loadCustomerReviews().then((result) => { if (!ignore) setData(result); })
      .catch((cause: unknown) => { if (!ignore) setError(cause instanceof ApiError ? cause.message : "Không thể tải đơn hàng và đánh giá."); })
      .finally(() => { if (!ignore) setLoading(false); });
    return () => { ignore = true; };
  }, [revision]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (saving || loading || !data.candidates.some((item) => item.id === itemId)) return;
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const review = await writeReview({ order_item_id: itemId, rating, comment: comment.trim() || undefined });
      setData((current) => ({ ...current, reviews: [review, ...current.reviews], candidates: current.candidates.filter((item) => item.id !== review.order_item_id) }));
      setItemId("");
      setComment("");
      setSuccess("Đã lưu đánh giá trên hệ thống.");
      setRevision((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Không thể gửi đánh giá. Vui lòng thử lại.");
      // A concurrent tab may already have reviewed this item. Refresh on demand, not by local deletion.
    } finally {
      setSaving(false);
    }
  }

  return <>
    <PageHeading title="Đánh giá sản phẩm" description="Chọn đúng dòng sản phẩm trong đơn đã nhận. Mỗi dòng chỉ được đánh giá một lần." />
    {success && <p role="status">{success}</p>}
    {loading && <p role="status">Đang tải đơn hàng và đánh giá…</p>}
    {error && <p role="alert">{error}</p>}
    {data.warning && <p role="alert">{data.warning}</p>}
    <button type="button" disabled={loading || saving} onClick={() => setRevision((value) => value + 1)}>Tải lại dữ liệu</button>
    {!loading && !error && !data.candidates.length && <p>Chưa có dòng sản phẩm đã nhận nào chưa được đánh giá.</p>}
    <form className="workspace-card workspace-form" onSubmit={(event) => void submit(event)}>
      <h3>Viết đánh giá</h3>
      <Field label="Sản phẩm trong đơn đã nhận">
        <select aria-label="Sản phẩm trong đơn đã nhận" required value={itemId} disabled={loading || saving} onChange={(event) => setItemId(event.target.value)}>
          <option value="">Chọn dòng sản phẩm</option>
          {data.candidates.map((item) => <option key={item.id} value={item.id}>{item.orderNumber} · {item.shopName} · {item.productName} · {item.sku}</option>)}
        </select>
      </Field>
      <Field label="Số sao"><select aria-label="Số sao" value={rating} disabled={saving} onChange={(event) => setRating(Number(event.target.value))}>{[5, 4, 3, 2, 1].map((value) => <option key={value} value={value}>{value} sao</option>)}</select></Field>
      <Field label="Nhận xét (không bắt buộc)"><textarea aria-label="Nhận xét" maxLength={2000} rows={3} disabled={saving} value={comment} onChange={(event) => setComment(event.target.value)} /></Field>
      <button className="btn btn-dark" disabled={loading || saving || !data.candidates.some((item) => item.id === itemId)}>{saving ? "Đang gửi…" : "Gửi đánh giá"}</button>
    </form>
    <h3>Đánh giá đã gửi</h3>
    {!loading && !error && !data.reviews.length && <p>Bạn chưa gửi đánh giá nào.</p>}
    <div className="workspace-stack">{data.reviews.map((review) => <article className="workspace-card" key={review.id}>
      <Link to={`/products/${review.product_id}`}>Xem sản phẩm</Link><p>{review.rating}/5 sao — {review.comment || "Không có nhận xét"}</p>
      <small>Mã dòng mua: {review.order_item_id}</small>
    </article>)}</div>
  </>;
}
