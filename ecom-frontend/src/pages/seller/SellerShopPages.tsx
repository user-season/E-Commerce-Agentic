import { useEffect, useState, type FormEvent } from "react";
import { sellerService, type SellerApplicationRead, type ShopRead } from "../../lib/api";
import { useShop } from "../../app/providers/ShopProvider";
import { Field, PageHeading, Pill } from "../../features/marketplace/components/WorkspaceLayout";

export function SellerRegistrationPage() {
  const shop = useShop();
  const [shopName, setShopName] = useState("");
  const [shopSlug, setShopSlug] = useState("");
  const [businessType, setBusinessType] = useState<"individual" | "company">("individual");
  const [submitting, setSubmitting] = useState(false);
  const [applications, setApplications] = useState<SellerApplicationRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const loadApplications = () => {
    setLoading(true);
    setLoadError(null);
    sellerService
      .getMyApplications()
      .then(setApplications)
      .catch(() => {
        setApplications([]);
        setLoadError("Không thể tải hồ sơ. Vui lòng thử lại.");
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadApplications();
  }, []);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const slug = shopSlug.trim().toLowerCase();
    if (!shopName.trim() || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug)) {
      shop.notify("Vui lòng nhập tên gian hàng và slug hợp lệ (chữ thường, số, dấu gạch ngang).");
      return;
    }

    setSubmitting(true);
    try {
      await sellerService.applySeller({
        shop_name: shopName.trim(),
        slug,
        business_type: businessType,
      });
      shop.notify("Gửi hồ sơ thành công. Vui lòng chờ Admin duyệt.");
      setShopName("");
      setShopSlug("");
      setBusinessType("individual");
      loadApplications();
    } catch {
      shop.notify("Gửi hồ sơ thất bại. Có thể bạn đã có hồ sơ đang chờ hoặc slug đã được sử dụng.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <PageHeading
        title="Đăng ký mở gian hàng"
        description="Gửi hồ sơ người bán để Admin kiểm duyệt."
      />
      <form className="workspace-card workspace-form" onSubmit={handleSubmit}>
        <Field label="Tên gian hàng">
          <input required minLength={3} maxLength={200} value={shopName}
            onChange={(event) => setShopName(event.target.value)} />
        </Field>
        <Field label="Đường dẫn gian hàng (slug)">
          <input required maxLength={220} pattern="[a-z0-9]+(?:-[a-z0-9]+)*"
            placeholder="cua-hang-naoh" value={shopSlug}
            onChange={(event) => setShopSlug(event.target.value.toLowerCase())} />
        </Field>
        <Field label="Loại hình kinh doanh">
          <select value={businessType}
            onChange={(event) => setBusinessType(event.target.value as "individual" | "company")}>
            <option value="individual">Cá nhân</option>
            <option value="company">Doanh nghiệp</option>
          </select>
        </Field>
        <button className="btn btn-dark" type="submit"
          disabled={submitting || !shopName.trim() || !shopSlug.trim()}>
          {submitting ? "Đang gửi hồ sơ..." : "Gửi hồ sơ đăng ký"}
        </button>
      </form>

      <h3>Hồ sơ đã gửi</h3>
      {loading ? (
        <div className="workspace-card"><p>Đang tải hồ sơ...</p></div>
      ) : loadError ? (
        <div className="workspace-card" role="alert">
          <p>{loadError}</p><button type="button" onClick={loadApplications}>Thử lại</button>
        </div>
      ) : applications.length === 0 ? (
        <div className="workspace-card"><p>Bạn chưa có hồ sơ đăng ký gian hàng nào.</p></div>
      ) : applications.map((application) => (
        <div className="workspace-card workspace-row" key={application.id}>
          <div>
            <b>{application.shop_name}</b>
            <p>Slug: {application.slug}</p>
            {application.rejection_reason && (
              <small style={{ color: "#dc2626" }}>Lý do từ chối: {application.rejection_reason}</small>
            )}
          </div>
          <Pill status={application.status} />
        </div>
      ))}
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
      ) : shops.map((store) => (
        <div className="workspace-card workspace-form" key={store.id}>
          <h3>{store.name}</h3>
          <p>Slug: {store.slug}</p>
          <p>Trạng thái: <Pill status={store.status} /></p>
          {store.description && <p>Mô tả: {store.description}</p>}
        </div>
      ))}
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
        <p>Quản lý nhân viên nâng cao chưa được kết nối với API.</p>
      </div>
    </>
  );
}
