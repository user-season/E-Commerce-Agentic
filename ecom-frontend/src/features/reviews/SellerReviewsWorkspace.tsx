import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router";
import { Star } from "lucide-react";
import {
  ApiError,
  reviewsService,
  sellerService,
  type SellerReviewPage,
  type SellerReviewRead,
  type ShopRead,
} from "../../lib/api";
import {
  Empty,
  PageHeading,
  Pill,
} from "../marketplace/components/WorkspaceLayout";

type ReplyFilter = "all" | "unreplied" | "replied";

const PAGE_SIZE = 10;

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

export function SellerReviewsWorkspace() {
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [selectedShopId, setSelectedShopId] = useState("");
  const [shopsLoading, setShopsLoading] = useState(true);
  const [shopsError, setShopsError] = useState<string | null>(null);

  const [reviewPage, setReviewPage] = useState<SellerReviewPage | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [page, setPage] = useState(1);
  const [replyFilter, setReplyFilter] = useState<ReplyFilter>("all");
  const [ratingFilter, setRatingFilter] = useState<string>("all");
  const [searchInput, setSearchInput] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [editingIds, setEditingIds] = useState<Record<string, boolean>>({});
  const [submittingId, setSubmittingId] = useState<string | null>(null);
  const [actionErrors, setActionErrors] = useState<Record<string, string>>({});
  const [actionNotices, setActionNotices] = useState<Record<string, string>>({});

  useEffect(() => {
    let cancelled = false;
    setShopsLoading(true);
    setShopsError(null);
    sellerService
      .getMyShops()
      .then((data) => {
        if (cancelled) return;
        setShops(data);
        setSelectedShopId((current) =>
          current && data.some((shop) => shop.id === current)
            ? current
            : (data[0]?.id ?? ""),
        );
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          setShopsError(
            cause instanceof ApiError
              ? cause.message
              : "Không thể tải danh sách gian hàng.",
          );
          setShops([]);
        }
      })
      .finally(() => {
        if (!cancelled) setShopsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const activeShop =
    shops.find((shop) => shop.id === selectedShopId) ?? shops[0] ?? null;

  useEffect(() => {
    if (!activeShop) {
      setReviewPage(null);
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    reviewsService
      .listSellerReviews(activeShop.id, {
        page,
        page_size: PAGE_SIZE,
        rating: ratingFilter === "all" ? undefined : Number(ratingFilter),
        replied:
          replyFilter === "all" ? undefined : replyFilter === "replied",
        search: appliedSearch || undefined,
      })
      .then((result) => {
        if (cancelled) return;
        if (result.total_pages > 0 && page > result.total_pages) {
          setPage(result.total_pages);
          return;
        }
        setReviewPage(result);
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          setError(
            cause instanceof ApiError
              ? cause.message
              : "Không thể tải danh sách đánh giá gian hàng.",
          );
          setReviewPage(null);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeShop?.id, page, replyFilter, ratingFilter, appliedSearch, refreshKey]);

  const handleSearchSubmit = (event: FormEvent) => {
    event.preventDefault();
    setPage(1);
    setAppliedSearch(searchInput.trim());
  };

  const handleReplySubmit = async (review: SellerReviewRead) => {
    if (!activeShop || submittingId) return;
    const text = (drafts[review.id] ?? "").trim();
    if (!text) {
      setActionErrors((current) => ({
        ...current,
        [review.id]: "Vui lòng nhập nội dung phản hồi.",
      }));
      return;
    }

    const wasUnreplied = !review.seller_reply;
    setSubmittingId(review.id);
    setActionErrors((current) => {
      const next = { ...current };
      delete next[review.id];
      return next;
    });
    setActionNotices((current) => {
      const next = { ...current };
      delete next[review.id];
      return next;
    });

    try {
      const updated = await reviewsService.replySellerReview(
        activeShop.id,
        review.id,
        text,
      );
      setReviewPage((current) => {
        if (!current) return current;
        const nextItems =
          replyFilter === "unreplied"
            ? current.items.filter((item) => item.id !== updated.id)
            : current.items.map((item) =>
                item.id === updated.id ? updated : item,
              );
        return {
          ...current,
          items: nextItems,
          total:
            replyFilter === "unreplied" && wasUnreplied
              ? Math.max(0, current.total - 1)
              : current.total,
          unreplied_count: wasUnreplied
            ? Math.max(0, current.unreplied_count - 1)
            : current.unreplied_count,
        };
      });
      setDrafts((current) => ({ ...current, [review.id]: "" }));
      setEditingIds((current) => ({ ...current, [review.id]: false }));
      setActionNotices((current) => ({
        ...current,
        [review.id]: wasUnreplied
          ? "Đã gửi phản hồi công khai tới khách hàng."
          : "Đã cập nhật phản hồi của gian hàng.",
      }));
      if (replyFilter === "unreplied") {
        setRefreshKey((value) => value + 1);
      }
    } catch (cause: unknown) {
      setActionErrors((current) => ({
        ...current,
        [review.id]:
          cause instanceof ApiError
            ? cause.message
            : "Không thể gửi phản hồi. Vui lòng thử lại.",
      }));
    } finally {
      setSubmittingId(null);
    }
  };

  const repliedCount = reviewPage
    ? Math.max(0, reviewPage.total_reviews - reviewPage.unreplied_count)
    : 0;
  const totalPages = reviewPage?.total_pages ?? 0;

  return (
    <>
      <PageHeading
        title="Đánh giá của khách hàng"
        description="Theo dõi đánh giá thực tế từ khách hàng đã nhận hàng và gửi phản hồi chính thức từ gian hàng."
        action={
          shops.length > 1 ? (
            <select
              aria-label="Chọn gian hàng"
              value={activeShop?.id ?? ""}
              onChange={(event) => {
                setSelectedShopId(event.target.value);
                setPage(1);
              }}
            >
              {shops.map((shop) => (
                <option key={shop.id} value={shop.id}>
                  {shop.name}
                </option>
              ))}
            </select>
          ) : undefined
        }
      />

      {shopsLoading ? (
        <div className="workspace-card">
          <p role="status">Đang tải thông tin gian hàng...</p>
        </div>
      ) : shopsError ? (
        <div className="workspace-card" role="alert">
          <p>{shopsError}</p>
        </div>
      ) : !activeShop ? (
        <div className="workspace-card">
          <p>Bạn chưa có gian hàng nào.</p>
        </div>
      ) : (
        <>
          {reviewPage && (
            <div className="workspace-metrics">
              <div className="workspace-metric">
                <small>Tổng đánh giá</small>
                <strong>{reviewPage.total_reviews}</strong>
                <span>Tất cả đơn đã đánh giá</span>
              </div>
              <div className="workspace-metric">
                <small>Điểm trung bình</small>
                <strong>
                  {reviewPage.total_reviews > 0
                    ? `${reviewPage.average_rating.toFixed(1)} / 5`
                    : "Chưa có"}
                </strong>
                <span>Đánh giá trên gian hàng</span>
              </div>
              <div className="workspace-metric">
                <small>Chờ phản hồi</small>
                <strong>{reviewPage.unreplied_count}</strong>
                <span>Cần shop phản hồi</span>
              </div>
              <div className="workspace-metric">
                <small>Đã phản hồi</small>
                <strong>{repliedCount}</strong>
                <span>Đã trả lời khách hàng</span>
              </div>
            </div>
          )}

          <form
            className="workspace-toolbar seller-review-toolbar"
            onSubmit={handleSearchSubmit}
          >
            <input
              type="search"
              aria-label="Tìm kiếm đánh giá"
              placeholder="Tìm theo tên sản phẩm, mã đơn, SKU, khách hàng..."
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
            <select
              aria-label="Lọc trạng thái phản hồi"
              value={replyFilter}
              onChange={(event) => {
                setReplyFilter(event.target.value as ReplyFilter);
                setPage(1);
              }}
            >
              <option value="all">Tất cả trạng thái</option>
              <option value="unreplied">Chưa phản hồi</option>
              <option value="replied">Đã phản hồi</option>
            </select>
            <select
              aria-label="Lọc số sao"
              value={ratingFilter}
              onChange={(event) => {
                setRatingFilter(event.target.value);
                setPage(1);
              }}
            >
              <option value="all">Tất cả số sao</option>
              {[5, 4, 3, 2, 1].map((star) => (
                <option key={star} value={String(star)}>
                  {star} sao
                </option>
              ))}
            </select>
            <button type="submit" className="mini-link">
              Lọc
            </button>
          </form>

          {loading ? (
            <div className="workspace-card">
              <p role="status">Đang tải danh sách đánh giá...</p>
            </div>
          ) : error ? (
            <div className="workspace-card" role="alert">
              <p>{error}</p>
              <button
                type="button"
                onClick={() => setRefreshKey((value) => value + 1)}
              >
                Thử lại
              </button>
            </div>
          ) : !reviewPage || reviewPage.items.length === 0 ? (
            <Empty
              title="Chưa có đánh giá phù hợp"
              detail={
                appliedSearch || replyFilter !== "all" || ratingFilter !== "all"
                  ? "Không tìm thấy đánh giá nào khớp bộ lọc hiện tại."
                  : "Khi khách hàng nhận hàng và đánh giá sản phẩm, đánh giá sẽ hiển thị tại đây."
              }
            />
          ) : (
            <div className="workspace-stack">
              {reviewPage.items.map((review) => {
                const isEditing = Boolean(editingIds[review.id]);
                const showComposer = !review.seller_reply || isEditing;
                const draftValue = drafts[review.id] ?? "";
                const isSaving = submittingId === review.id;
                return (
                  <article className="workspace-card seller-review-card" key={review.id}>
                    <div className="workspace-row seller-review-head">
                      <div>
                        <Link
                          to={`/products/${review.product_id}?tab=reviews`}
                          className="seller-review-product-link"
                        >
                          {review.product_name}
                        </Link>
                        <p className="seller-review-meta">
                          Mã đơn: <code>{review.order_number}</code> · SKU:{" "}
                          <code>{review.sku_snapshot}</code> ·{" "}
                          {formatDateTime(review.created_at)}
                        </p>
                      </div>
                      <div className="seller-review-badges">
                        <Pill
                          status={
                            review.seller_reply
                              ? "Đã phản hồi"
                              : "Chờ phản hồi"
                          }
                        />
                        {review.status !== "visible" && (
                          <Pill status={review.status} />
                        )}
                      </div>
                    </div>

                    <div className="seller-review-author-row">
                      <ReviewStars rating={review.rating} />
                      <strong>{review.author_name}</strong>
                    </div>

                    <p className="seller-review-comment">
                      {review.comment ||
                        "Khách hàng không để lại nhận xét chi tiết."}
                    </p>

                    {review.seller_reply && !isEditing && (
                      <div className="seller-reply-box">
                        <div className="seller-reply-box-head">
                          <strong>Phản hồi của gian hàng</strong>
                          {review.seller_replied_at && (
                            <small>
                              {formatDateTime(review.seller_replied_at)}
                            </small>
                          )}
                        </div>
                        <p>{review.seller_reply}</p>
                        <div className="seller-reply-box-actions">
                          <button
                            type="button"
                            onClick={() => {
                              setDrafts((current) => ({
                                ...current,
                                [review.id]: review.seller_reply ?? "",
                              }));
                              setEditingIds((current) => ({
                                ...current,
                                [review.id]: true,
                              }));
                            }}
                          >
                            Chỉnh sửa phản hồi
                          </button>
                        </div>
                      </div>
                    )}

                    {actionNotices[review.id] && (
                      <p role="status" className="seller-review-notice">
                        {actionNotices[review.id]}
                      </p>
                    )}
                    {actionErrors[review.id] && (
                      <p role="alert" className="checkout-error">
                        {actionErrors[review.id]}
                      </p>
                    )}

                    {showComposer && (
                      <div className="seller-reply-composer">
                        <textarea
                          rows={2}
                          maxLength={2000}
                          aria-label={`Phản hồi đánh giá của ${review.author_name}`}
                          placeholder="Nhập phản hồi lịch sự và hữu ích tới khách hàng..."
                          disabled={isSaving}
                          value={draftValue}
                          onChange={(event) =>
                            setDrafts((current) => ({
                              ...current,
                              [review.id]: event.target.value,
                            }))
                          }
                        />
                        <div className="actions">
                          <button
                            type="button"
                            className="btn btn-dark"
                            disabled={isSaving || !draftValue.trim()}
                            onClick={() => void handleReplySubmit(review)}
                          >
                            {isSaving
                              ? "Đang gửi..."
                              : review.seller_reply
                                ? "Lưu phản hồi"
                                : "Gửi phản hồi"}
                          </button>
                          {isEditing && (
                            <button
                              type="button"
                              disabled={isSaving}
                              onClick={() =>
                                setEditingIds((current) => ({
                                  ...current,
                                  [review.id]: false,
                                }))
                              }
                            >
                              Hủy
                            </button>
                          )}
                        </div>
                      </div>
                    )}
                  </article>
                );
              })}

              {totalPages > 1 && (
                <nav
                  aria-label="Phân trang đánh giá gian hàng"
                  className="workspace-row"
                >
                  <button
                    type="button"
                    disabled={page <= 1 || loading}
                    onClick={() => setPage((current) => current - 1)}
                  >
                    Trước
                  </button>
                  <span>
                    Trang {page} / {totalPages}
                  </span>
                  <button
                    type="button"
                    disabled={page >= totalPages || loading}
                    onClick={() => setPage((current) => current + 1)}
                  >
                    Tiếp
                  </button>
                </nav>
              )}
            </div>
          )}
        </>
      )}
    </>
  );
}
