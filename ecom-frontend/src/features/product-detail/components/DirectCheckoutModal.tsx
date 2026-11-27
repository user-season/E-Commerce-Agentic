import { useEffect, useState, type FormEvent } from "react";
import {
  ArrowRight,
  MapPin,
  Minus,
  Package,
  Plus,
  RefreshCw,
  ShieldCheck,
  Truck,
  X,
  Zap,
} from "lucide-react";
import { vnd, type Product, type Variant } from "../../../data/store";
import { useDirectCheckout } from "../hooks/useDirectCheckout";

type Props = {
  open: boolean;
  onClose: () => void;
  product: Product;
  variant: Variant;
  variantLabel: string;
  unitPrice: number;
  quantity: number;
  onQuantityChange: (nextQty: number) => void;
};

export function DirectCheckoutModal({
  open,
  onClose,
  product,
  variant,
  variantLabel,
  unitPrice,
  quantity,
  onQuantityChange,
}: Props) {
  const checkout = useDirectCheckout({
    open,
    variantId: variant.id,
    quantity,
    maxStock: variant.stock,
    onSuccess: onClose,
  });

  const [showNewAddress, setShowNewAddress] = useState(false);
  const [recipientName, setRecipientName] = useState("");
  const [recipientPhone, setRecipientPhone] = useState("");
  const [province, setProvince] = useState("");
  const [district, setDistrict] = useState("");
  const [ward, setWard] = useState("");
  const [addressLine, setAddressLine] = useState("");
  const [formError, setFormError] = useState("");

  useEffect(() => {
    if (!open) {
      setShowNewAddress(false);
      setFormError("");
      return;
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !checkout.submitting) onClose();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, checkout.submitting, onClose]);

  if (!open) return null;

  const displayedUnitPrice = checkout.quote?.line.unit_price ?? unitPrice;
  const displayedSubtotal = checkout.quote?.subtotal_amount ?? unitPrice * quantity;
  const displayedTotal = checkout.quote?.total_amount ?? unitPrice * quantity;
  const needsAddressForm =
    showNewAddress || (!checkout.addressesLoading && checkout.addresses.length === 0);

  const handleSaveAddress = async (event: FormEvent) => {
    event.preventDefault();
    if (!recipientName.trim() || !recipientPhone.trim() || !province.trim() || !addressLine.trim()) {
      setFormError("Vui lòng điền đầy đủ họ tên, số điện thoại, tỉnh/thành và địa chỉ chi tiết.");
      return;
    }
    setFormError("");
    const ok = await checkout.createInlineAddress({
      recipient_name: recipientName.trim(),
      recipient_phone: recipientPhone.trim(),
      province: province.trim(),
      district: district.trim(),
      ward: ward.trim(),
      address_line: addressLine.trim(),
    });
    if (ok) {
      setShowNewAddress(false);
      setRecipientName("");
      setRecipientPhone("");
      setProvince("");
      setDistrict("");
      setWard("");
      setAddressLine("");
    }
  };

  return (
    <div
      className="direct-checkout-backdrop"
      onMouseDown={() => {
        if (!checkout.submitting) onClose();
      }}
    >
      <div
        className="direct-checkout-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="direct-checkout-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header className="direct-checkout-header">
          <div>
            <span className="eyebrow">
              <Zap size={12} aria-hidden="true" /> THANH TOÁN TRỰC TIẾP
            </span>
            <h2 id="direct-checkout-title">Mua ngay không cần vào giỏ hàng</h2>
          </div>
          <button
            type="button"
            className="icon-button"
            aria-label="Đóng thanh toán nhanh"
            disabled={checkout.submitting}
            onClick={onClose}
          >
            <X size={20} />
          </button>
        </header>

        <div className="direct-checkout-body">
          {/* Selected Product & Quantity */}
          <section className="direct-checkout-product" aria-label="Sản phẩm đặt mua">
            <div className="direct-checkout-thumb">
              {product.image ? (
                <img src={product.image} alt={product.name} />
              ) : (
                <div className="product-photo-fallback" aria-hidden="true">
                  <Package size={24} />
                </div>
              )}
            </div>
            <div className="direct-checkout-product-info">
              <strong>{product.name}</strong>
              <span className="direct-checkout-sku">Phiên bản: {variantLabel}</span>
              <div className="direct-checkout-product-row">
                <span className="direct-checkout-unit">{vnd(displayedUnitPrice)}</span>
                <div className="quantity">
                  <button
                    type="button"
                    disabled={checkout.submitting || checkout.recovering || quantity <= 1}
                    onClick={() => onQuantityChange(quantity - 1)}
                    aria-label="Giảm số lượng mua ngay"
                  >
                    <Minus size={13} />
                  </button>
                  <span>{quantity}</span>
                  <button
                    type="button"
                    disabled={
                      checkout.submitting ||
                      checkout.recovering ||
                      quantity >= Math.min(variant.stock, 99)
                    }
                    onClick={() => onQuantityChange(quantity + 1)}
                    aria-label="Tăng số lượng mua ngay"
                  >
                    <Plus size={13} />
                  </button>
                </div>
              </div>
            </div>
          </section>

          {/* Shipping Address */}
          <section className="direct-checkout-section">
            <div className="direct-checkout-section-head">
              <h3>
                <MapPin size={16} aria-hidden="true" /> Địa chỉ nhận hàng
              </h3>
              {checkout.addresses.length > 0 && !checkout.recovering && (
                <button
                  type="button"
                  className="direct-checkout-text-btn"
                  onClick={() => setShowNewAddress((prev) => !prev)}
                >
                  {showNewAddress ? "Chọn địa chỉ có sẵn" : "+ Thêm địa chỉ mới"}
                </button>
              )}
            </div>

            {checkout.addressesLoading ? (
              <p className="direct-checkout-status" role="status">
                Đang tải địa chỉ giao hàng...
              </p>
            ) : needsAddressForm ? (
              <form className="direct-address-form" onSubmit={handleSaveAddress}>
                <div className="direct-address-grid">
                  <input
                    type="text"
                    placeholder="Họ và tên người nhận *"
                    value={recipientName}
                    onChange={(e) => setRecipientName(e.target.value)}
                    disabled={checkout.savingAddress}
                    required
                  />
                  <input
                    type="tel"
                    placeholder="Số điện thoại *"
                    value={recipientPhone}
                    onChange={(e) => setRecipientPhone(e.target.value)}
                    disabled={checkout.savingAddress}
                    required
                  />
                  <input
                    type="text"
                    placeholder="Tỉnh / Thành phố *"
                    value={province}
                    onChange={(e) => setProvince(e.target.value)}
                    disabled={checkout.savingAddress}
                    required
                  />
                  <input
                    type="text"
                    placeholder="Quận / Huyện"
                    value={district}
                    onChange={(e) => setDistrict(e.target.value)}
                    disabled={checkout.savingAddress}
                  />
                  <input
                    type="text"
                    placeholder="Phường / Xã"
                    value={ward}
                    onChange={(e) => setWard(e.target.value)}
                    disabled={checkout.savingAddress}
                  />
                  <input
                    type="text"
                    placeholder="Số nhà, tên đường *"
                    value={addressLine}
                    onChange={(e) => setAddressLine(e.target.value)}
                    disabled={checkout.savingAddress}
                    required
                  />
                </div>
                {(formError || checkout.addressError) && (
                  <p className="direct-checkout-error" role="alert">
                    {formError || checkout.addressError}
                  </p>
                )}
                <button
                  type="submit"
                  className="btn btn-dark direct-address-save"
                  disabled={checkout.savingAddress}
                >
                  {checkout.savingAddress ? "Đang lưu địa chỉ..." : "Lưu & dùng địa chỉ này"}
                </button>
              </form>
            ) : (
              <div className="checkout-options">
                {checkout.addresses.map((address) => (
                  <label className="checkout-option" key={address.id}>
                    <input
                      type="radio"
                      name="direct-checkout-address"
                      checked={address.id === checkout.addressId}
                      disabled={checkout.submitting || checkout.recovering}
                      onChange={() => checkout.setAddressId(address.id)}
                    />
                    <span>
                      <strong>
                        {address.recipient_name} · {address.recipient_phone}
                      </strong>
                      <small>
                        {[
                          address.address_line,
                          address.ward,
                          address.district,
                          address.province,
                        ]
                          .filter(Boolean)
                          .join(", ")}
                      </small>
                      {address.is_default && <em>Mặc định</em>}
                    </span>
                  </label>
                ))}
              </div>
            )}
          </section>

          {/* Payment & Server Quote Summary */}
          <section className="direct-checkout-summary">
            <div className="direct-checkout-cod-pill">
              <Truck size={16} aria-hidden="true" />
              <span>Thanh toán khi nhận hàng (COD) · Miễn phí vận chuyển</span>
            </div>

            <div className="direct-checkout-row">
              <span>Tạm tính ({quantity} sản phẩm)</span>
              <strong>{vnd(displayedSubtotal)}</strong>
            </div>
            <div className="direct-checkout-row">
              <span>Phí vận chuyển</span>
              <strong className="direct-checkout-free">Miễn phí</strong>
            </div>
            <div className="direct-checkout-total">
              <span>Tổng cần trả khi nhận</span>
              <strong>{vnd(displayedTotal)}</strong>
            </div>

            {checkout.quoteLoading && (
              <p className="direct-checkout-status" role="status">
                Đang xác nhận báo giá COD từ hệ thống...
              </p>
            )}
            {checkout.quoteError && (
              <div className="direct-checkout-error" role="alert">
                <span>{checkout.quoteError}</span>
                <button
                  type="button"
                  className="direct-checkout-retry-link"
                  onClick={checkout.refreshQuote}
                >
                  <RefreshCw size={13} /> Tải lại báo giá
                </button>
              </div>
            )}
            {checkout.error && (
              <p className="direct-checkout-error" role="alert">
                {checkout.error}
              </p>
            )}
          </section>
        </div>

        <footer className="direct-checkout-footer">
          <div className="direct-checkout-note">
            <ShieldCheck size={15} aria-hidden="true" />
            <span>Giỏ hàng hiện tại của bạn được giữ nguyên, không bị ảnh hưởng.</span>
          </div>
          <button
            type="button"
            className="btn btn-brand direct-checkout-submit"
            disabled={!checkout.canSubmit || checkout.submitting}
            onClick={() => void checkout.placeDirectOrder()}
          >
            {checkout.submitting
              ? "Đang tạo đơn hàng..."
              : checkout.recovering
              ? "Kiểm tra lại đơn vừa gửi"
              : "Đặt hàng COD ngay"}
            <ArrowRight size={17} />
          </button>
        </footer>
      </div>
    </div>
  );
}
