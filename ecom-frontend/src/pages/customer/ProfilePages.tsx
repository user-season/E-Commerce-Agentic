import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { useAuth } from "../../app/providers/AuthProvider";
import { useShop } from "../../app/providers/ShopProvider";
import { usersService, type AddressRead } from "../../lib/api";
import {
  Field,
  PageHeading,
} from "../../features/marketplace/components/WorkspaceLayout";

export function ProfilePage() {
  const { user } = useAuth();

  return (
    <>
      <PageHeading
        title="Hồ sơ cá nhân"
        description="Thông tin tài khoản được lấy trực tiếp từ máy chủ cơ sở dữ liệu."
      />
      <div className="workspace-card workspace-form">
        <Field label="Họ và tên">
          <input readOnly value={user?.name ?? ""} />
        </Field>
        <Field label="Email đăng ký">
          <input readOnly type="email" value={user?.email ?? ""} />
        </Field>
        <Field label="Trạng thái tài khoản">
          <input readOnly value={user?.status ?? ""} />
        </Field>
        <Field label="Vai trò / Quyền hạn">
          <input readOnly value={user?.roles?.join(", ") || "CUSTOMER"} />
        </Field>
      </div>
    </>
  );
}

export function SecurityPage() {
  const { notify } = useShop();
  const [oldPass, setOldPass] = useState("");
  const [pass, setPass] = useState("");
  const [confirm, setConfirm] = useState("");

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (pass.length < 12 || pass !== confirm) {
      return notify(
        "Mật khẩu mới phải từ 12 ký tự trở lên và trùng khớp xác nhận",
      );
    }
    notify("Biểu mẫu hợp lệ.");
    setOldPass("");
    setPass("");
    setConfirm("");
  };

  return (
    <>
      <PageHeading
        title="Bảo mật tài khoản"
        description="Thiết lập mật khẩu và phương thức xác thực cho tài khoản."
      />
      <form className="workspace-card workspace-form" onSubmit={handleSubmit}>
        <Field label="Mật khẩu hiện tại">
          <input
            type="password"
            required
            value={oldPass}
            onChange={(e) => setOldPass(e.target.value)}
          />
        </Field>
        <Field label="Mật khẩu mới (tối thiểu 12 ký tự)">
          <input
            type="password"
            minLength={12}
            required
            value={pass}
            onChange={(e) => setPass(e.target.value)}
          />
        </Field>
        <Field label="Xác nhận mật khẩu mới">
          <input
            type="password"
            minLength={12}
            required
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
          />
        </Field>
        <button className="btn btn-dark" type="submit">
          Đổi mật khẩu
        </button>
      </form>
    </>
  );
}

export function AddressPage() {
  const shop = useShop();
  const [addresses, setAddresses] = useState<AddressRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [recipientName, setRecipientName] = useState("");
  const [recipientPhone, setRecipientPhone] = useState("");
  const [province, setProvince] = useState("");
  const [district, setDistrict] = useState("");
  const [ward, setWard] = useState("");
  const [addressLine, setAddressLine] = useState("");
  const [isDefault, setIsDefault] = useState(false);
  const [saving, setSaving] = useState(false);

  const loadAddresses = () => {
    setLoading(true);
    usersService
      .listAddresses()
      .then((data) => setAddresses(data))
      .catch(() => setAddresses([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadAddresses();
  }, []);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    if (
      !recipientName.trim() ||
      !recipientPhone.trim() ||
      !addressLine.trim() ||
      !province.trim()
    ) {
      shop.notify("Vui lòng điền đầy đủ họ tên, SĐT, địa chỉ và tỉnh/thành");
      return;
    }
    setSaving(true);
    try {
      await usersService.addAddress({
        recipient_name: recipientName.trim(),
        recipient_phone: recipientPhone.trim(),
        province: province.trim(),
        district: district.trim(),
        ward: ward.trim(),
        address_line: addressLine.trim(),
        is_default: isDefault,
      });
      shop.notify("Đã lưu địa chỉ mới vào cơ sở dữ liệu");
      setRecipientName("");
      setRecipientPhone("");
      setProvince("");
      setDistrict("");
      setWard("");
      setAddressLine("");
      setIsDefault(false);
      loadAddresses();
    } catch {
      shop.notify("Lưu địa chỉ thất bại");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!window.confirm("Bạn có chắc chắn muốn xóa địa chỉ này?")) return;
    try {
      await usersService.deleteAddress(id);
      shop.notify("Đã xóa địa chỉ khỏi hệ thống");
      loadAddresses();
    } catch {
      shop.notify("Xóa địa chỉ thất bại");
    }
  };

  return (
    <>
      <PageHeading
        title="Sổ địa chỉ"
        description="Quản lý các địa chỉ nhận hàng được lưu trong cơ sở dữ liệu của bạn."
      />

      {loading ? (
        <div className="workspace-card">
          <p>Đang tải danh sách địa chỉ từ database...</p>
        </div>
      ) : addresses.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa lưu địa chỉ nhận hàng nào trong cơ sở dữ liệu.</p>
        </div>
      ) : (
        <div className="address-grid">
          {addresses.map((a) => (
            <div className="workspace-card" key={a.id}>
              <strong>
                {a.recipient_name}{" "}
                {a.is_default && (
                  <small className="default-chip">Mặc định</small>
                )}
              </strong>
              <p>SĐT: {a.recipient_phone}</p>
              <p>
                {a.address_line}, {a.ward}, {a.district}, {a.province}
              </p>
              <div className="actions">
                <button type="button" onClick={() => handleDelete(a.id)}>
                  Xóa địa chỉ
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <form className="workspace-card workspace-form" onSubmit={handleSave}>
        <h3>Thêm địa chỉ giao hàng mới</h3>
        <Field label="Họ tên người nhận">
          <input
            required
            placeholder="Nguyễn Văn A"
            value={recipientName}
            onChange={(e) => setRecipientName(e.target.value)}
          />
        </Field>
        <Field label="Số điện thoại người nhận">
          <input
            required
            placeholder="0901234567"
            value={recipientPhone}
            onChange={(e) => setRecipientPhone(e.target.value)}
          />
        </Field>
        <div className="form-two">
          <Field label="Tỉnh / Thành phố">
            <input
              required
              placeholder="TP. Hồ Chí Minh"
              value={province}
              onChange={(e) => setProvince(e.target.value)}
            />
          </Field>
          <Field label="Quận / Huyện">
            <input
              placeholder="Quận 1"
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
            />
          </Field>
        </div>
        <Field label="Phường / Xã">
          <input
            placeholder="Phường Bến Nghé"
            value={ward}
            onChange={(e) => setWard(e.target.value)}
          />
        </Field>
        <Field label="Địa chỉ cụ thể (Số nhà, tên đường)">
          <input
            required
            placeholder="Số 123 đường Lê Lợi"
            value={addressLine}
            onChange={(e) => setAddressLine(e.target.value)}
          />
        </Field>
        <label
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            fontSize: "12px",
            cursor: "pointer",
          }}
        >
          <input
            type="checkbox"
            checked={isDefault}
            onChange={(e) => setIsDefault(e.target.checked)}
          />
          Đặt làm địa chỉ nhận hàng mặc định
        </label>
        <div className="actions">
          <button className="btn btn-dark" type="submit" disabled={saving}>
            {saving ? "Đang lưu..." : "Lưu"}
          </button>
        </div>
      </form>
    </>
  );
}

export function DeleteDemoAccountPage() {
  const { logout } = useAuth();
  const { notify } = useShop();
  const navigate = useNavigate();

  return (
    <>
      <PageHeading
        title="Quản lý tài khoản & Phiên đăng nhập"
        description="Đăng xuất hoặc kết thúc phiên hoạt động trên trình duyệt."
      />
      <div className="workspace-card workspace-form">
        {/* <p>
          Bạn đang đăng nhập phiên tài khoản bảo mật bằng JWT lưu trữ an toàn
          trong bộ nhớ.
        </p> */}
        <div className="actions">
          <button
            type="button"
            className="btn btn-dark"
            onClick={() => {
              logout();
              notify("Đã đăng xuất khỏi tài khoản");
              navigate("/");
            }}
          >
            Đăng xuất tài khoản
          </button>
        </div>
      </div>
    </>
  );
}
