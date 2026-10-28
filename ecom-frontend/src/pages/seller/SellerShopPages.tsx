import { useEffect, useState, type FormEvent } from "react";
import { sellerService, type SellerApplicationRead, type ShopRead } from "../../lib/api";
import { useShop } from "../../app/providers/ShopProvider";
import { Field, PageHeading, Pill } from "../../features/marketplace/components/WorkspaceLayout";

export function SellerRegistrationPage() {
  const shop = useShop();
  const [shopName, setShopName] = useState("");
  const [businessEmail, setBusinessEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [taxId, setTaxId] = useState("");
  const [identityCard, setIdentityCard] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [applications, setApplications] = useState<SellerApplicationRead[]>([]);
  const [loading, setLoading] = useState(true);

  const loadApplications = () => {
    setLoading(true);
    sellerService
      .getMyApplications()
      .then((data) => setApplications(data))
      .catch(() => setApplications([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadApplications();
  }, []);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!shopName.trim() || !businessEmail.includes("@") || !phone.trim()) {
      shop.notify("Vui lòng điền đầy đủ tên gian hàng, email và số điện thoại");
      return;
    }
    setSubmitting(true);
    try {
      await sellerService.applySeller({
        shop_name: shopName.trim(),
        business_email: businessEmail.trim().toLowerCase(),
        phone: phone.trim(),
        tax_id: taxId.trim() || undefined,
        identity_card: identityCard.trim() || undefined,
      });
      shop.notify("Gửi hồ sơ đăng ký gian hàng thành công! Vui lòng chờ Admin duyệt.");
      setShopName("");
      setBusinessEmail("");
      setPhone("");
      setTaxId("");
      setIdentityCard("");
      loadApplications();
    } catch {
      shop.notify("Gửi hồ sơ thất bại hoặc bạn đã có hồ sơ đang chờ duyệt");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <PageHeading
        title="Đăng ký mở gian hàng (Seller Application)"
        description="Gửi hồ sơ đăng ký người bán lên hệ thống. Admin sẽ kiểm duyệt và cấp quyền Seller cho bạn."
      />
      <form className="workspace-card workspace-form" onSubmit={handleSubmit}>
        <Field label="Tên gian hàng">
          <input
            required
            placeholder="Ví dụ: Cửa hàng Công nghệ NAOH"
            value={shopName}
            onChange={(e) => setShopName(e.target.value)}
          />
        </Field>
        <Field label="Email kinh doanh">
          <input
            type="email"
            required
            placeholder="seller@example.com"
            value={businessEmail}
            onChange={(e) => setBusinessEmail(e.target.value)}
          />
        </Field>
        <Field label="Số điện thoại liên hệ">
          <input
            required
            placeholder="0901234567"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
          />
        </Field>
        <div className="form-two">
          <Field label="Mã số thuế (tùy chọn)">
            <input
              placeholder="0123456789"
              value={taxId}
              onChange={(e) => setTaxId(e.target.value)}
            />
          </Field>
          <Field label="Số CCCD / CMND (tùy chọn)">
            <input
              placeholder="001234567890"
              value={identityCard}
              onChange={(e) => setIdentityCard(e.target.value)}
            />
          </Field>
        </div>
        <button
          className="btn btn-dark"
          type="submit"
          disabled={submitting || !shopName || !businessEmail || !phone}
        >
          {submitting ? "Đang gửi hồ sơ..." : "Gửi hồ sơ đăng ký"}
        </button>
      </form>

      <h3>Hồ sơ đã gửi của bạn</h3>
      {loading ? (
        <div className="workspace-card"><p>Đang tải danh sách hồ sơ từ DB...</p></div>
      ) : applications.length === 0 ? (
        <div className="workspace-card"><p>Bạn chưa có hồ sơ đăng ký gian hàng nào.</p></div>
      ) : (
        applications.map((x) => (
          <div className="workspace-card workspace-row" key={x.id}>
            <div>
              <b>{x.shop_name}</b>
              <p>Email: {x.business_email} · SĐT: {x.phone}</p>
              {x.rejection_reason && (
                <small style={{ color: "#dc2626" }}>Lý do từ chối: {x.rejection_reason}</small>
              )}
            </div>
            <Pill status={x.status} />
          </div>
        ))
      )}
    </>
  );
}

export function SellerShopSettingsPage() {
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    sellerService
      .getMyShops()
      .then((data) => setShops(data))
      .catch(() => setShops([]))
      .finally(() => setLoading(false));
  }, []);

  return (
    <>
      <PageHeading
        title="Thông tin gian hàng"
        description="Thông tin gian hàng của bạn được lưu trữ trong cơ sở dữ liệu."
      />
      {loading ? (
        <div className="workspace-card"><p>Đang tải thông tin gian hàng...</p></div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa sở hữu gian hàng nào đang hoạt động.</p>
        </div>
      ) : (
        shops.map((s) => (
          <div className="workspace-card workspace-form" key={s.id}>
            <h3>{s.name}</h3>
            <p>Slug: {s.slug}</p>
            <p>Trạng thái: <Pill status={s.status} /></p>
            {s.description && <p>Mô tả: {s.description}</p>}
          </div>
        ))
      )}
    </>
  );
}

export function SellerStaffPage() {
  return (
    <>
      <PageHeading
        title="Nhân viên & phân quyền"
        description="Quản lý danh sách thành viên trong gian hàng."
      />
      <div className="workspace-card">
        <p>Chưa có nhân viên nào được mời vào gian hàng này.</p>
      </div>
    </>
  );
}
