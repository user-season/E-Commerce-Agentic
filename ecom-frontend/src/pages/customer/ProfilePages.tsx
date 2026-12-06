import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { useAuth } from "../../app/providers/AuthProvider";
import { useShop } from "../../app/providers/ShopProvider";
import {
  ApiError,
  authService,
  usersService,
  type AddressRead,
} from "../../lib/api";
import type { AddressCreate } from "../../lib/api/services/usersService";
import {
  Field,
  PageHeading,
} from "../../features/marketplace/components/WorkspaceLayout";
import { toast } from "../../lib/toast";

export function ProfilePage() {
  const { user, updateProfile } = useAuth();
  const [fullName, setFullName] = useState(user?.name ?? "");
  const [phone, setPhone] = useState(user?.phone ?? "");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setFullName(user?.name ?? "");
    setPhone(user?.phone ?? "");
  }, [user?.name, user?.phone]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const trimmedName = fullName.trim();
    const trimmedPhone = phone.trim();
    if (trimmedName.length < 2 || trimmedName.length > 150) {
      toast.warning("Họ và tên phải từ 2 đến 150 ký tự.");
      return;
    }
    if (trimmedPhone && (trimmedPhone.length < 8 || trimmedPhone.length > 20)) {
      toast.warning("Số điện thoại phải từ 8 đến 20 ký tự.");
      return;
    }

    setSaving(true);
    try {
      await updateProfile({
        full_name: trimmedName,
        phone: trimmedPhone || null,
      });
      toast.success("Đã cập nhật hồ sơ cá nhân trên máy chủ.");
    } catch (cause) {
      toast.error(
        cause instanceof ApiError
          ? cause.message
          : "Không thể cập nhật hồ sơ cá nhân.",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeading
        title="Hồ sơ cá nhân"
        description="Xem và cập nhật thông tin tài khoản của bạn trên máy chủ."
      />
      <form
        className="workspace-card workspace-form"
        onSubmit={(event) => void handleSubmit(event)}
      >
        <Field label="Họ và tên">
          <input
            required
            minLength={2}
            maxLength={150}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
          />
        </Field>
        <Field label="Số điện thoại (tùy chọn)">
          <input
            type="tel"
            maxLength={20}
            placeholder="0901234567"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
          />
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
        <div className="actions">
          <button className="btn btn-dark" type="submit" disabled={saving}>
            {saving ? "Đang lưu..." : "Lưu thay đổi"}
          </button>
        </div>
      </form>
    </>
  );
}

export function SecurityPage() {
  const [oldPass, setOldPass] = useState("");
  const [pass, setPass] = useState("");
  const [confirm, setConfirm] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (pass.length < 12 || pass.length > 128 || pass !== confirm) {
      toast.warning("Mật khẩu mới cần từ 12 đến 128 ký tự và trùng khớp xác nhận.");
      return;
    }

    setSubmitting(true);
    try {
      await authService.changePassword({
        current_password: oldPass,
        new_password: pass,
      });
      setOldPass("");
      setPass("");
      setConfirm("");
      toast.success("Đổi mật khẩu thành công. Các phiên đăng nhập khác đã bị thu hồi.");
    } catch (cause) {
      toast.error(
        cause instanceof ApiError
          ? cause.message
          : "Đổi mật khẩu thất bại. Vui lòng thử lại.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <PageHeading
        title="Bảo mật tài khoản"
        description="Thiết lập mật khẩu và phương thức xác thực cho tài khoản."
      />
      <form
        className="workspace-card workspace-form"
        onSubmit={(event) => void handleSubmit(event)}
      >
        <Field label="Mật khẩu hiện tại">
          <input
            type="password"
            autoComplete="current-password"
            required
            value={oldPass}
            onChange={(e) => setOldPass(e.target.value)}
          />
        </Field>
        <Field label="Mật khẩu mới (12–128 ký tự)">
          <input
            type="password"
            autoComplete="new-password"
            minLength={12}
            maxLength={128}
            required
            value={pass}
            onChange={(e) => setPass(e.target.value)}
          />
        </Field>
        <Field label="Xác nhận mật khẩu mới">
          <input
            type="password"
            autoComplete="new-password"
            minLength={12}
            maxLength={128}
            required
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
          />
        </Field>
        <button className="btn btn-dark" type="submit" disabled={submitting}>
          {submitting ? "Đang đổi mật khẩu..." : "Đổi mật khẩu"}
        </button>
      </form>
    </>
  );
}

export function validateAddressPayload(payload: AddressCreate): string | null {
  const recipientName = payload.recipient_name.trim();
  const recipientPhone = payload.recipient_phone.trim();
  const province = payload.province.trim();
  const district = (payload.district ?? "").trim();
  const ward = (payload.ward ?? "").trim();
  const addressLine = payload.address_line.trim();

  if (recipientName.length < 2 || recipientName.length > 150) {
    return "Họ tên người nhận phải từ 2 đến 150 ký tự";
  }
  if (recipientPhone.length < 8 || recipientPhone.length > 20) {
    return "Số điện thoại người nhận phải từ 8 đến 20 ký tự";
  }
  if (province.length < 1 || province.length > 100) {
    return "Vui lòng nhập tỉnh/thành phố (tối đa 100 ký tự)";
  }
  if (district.length > 100) {
    return "Quận/huyện tối đa 100 ký tự";
  }
  if (ward.length > 100) {
    return "Phường/xã tối đa 100 ký tự";
  }
  if (addressLine.length < 3) {
    return "Địa chỉ cụ thể phải có ít nhất 3 ký tự";
  }
  return null;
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
      .catch(() => {
        setAddresses([]);
        toast.error("Không thể tải danh sách địa chỉ.", {
          id: "addresses-load-error",
        });
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadAddresses();
  }, []);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    const payload: AddressCreate = {
      recipient_name: recipientName.trim(),
      recipient_phone: recipientPhone.trim(),
      province: province.trim(),
      district: district.trim(),
      ward: ward.trim(),
      address_line: addressLine.trim(),
      is_default: isDefault,
    };
    const validationError = validateAddressPayload(payload);
    if (validationError) {
      shop.notify(validationError);
      return;
    }
    setSaving(true);
    try {
      await usersService.addAddress(payload);
      shop.notify("Đã lưu địa chỉ mới vào cơ sở dữ liệu");
      setRecipientName("");
      setRecipientPhone("");
      setProvince("");
      setDistrict("");
      setWard("");
      setAddressLine("");
      setIsDefault(false);
      loadAddresses();
    } catch (err) {
      shop.notify(
        err instanceof ApiError ? err.message : "Lưu địa chỉ thất bại",
      );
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
                {[a.address_line, a.ward, a.district, a.province]
                  .filter(Boolean)
                  .join(", ")}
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
            minLength={2}
            maxLength={150}
            placeholder="Nguyễn Văn A"
            value={recipientName}
            onChange={(e) => setRecipientName(e.target.value)}
          />
        </Field>
        <Field label="Số điện thoại người nhận">
          <input
            required
            minLength={8}
            maxLength={20}
            placeholder="0901234567"
            value={recipientPhone}
            onChange={(e) => setRecipientPhone(e.target.value)}
          />
        </Field>
        <div className="form-two">
          <Field label="Tỉnh / Thành phố">
            <input
              required
              maxLength={100}
              placeholder="TP. Hồ Chí Minh"
              value={province}
              onChange={(e) => setProvince(e.target.value)}
            />
          </Field>
          <Field label="Quận / Huyện">
            <input
              maxLength={100}
              placeholder="Quận 1"
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
            />
          </Field>
        </div>
        <Field label="Phường / Xã">
          <input
            maxLength={100}
            placeholder="Phường Bến Nghé"
            value={ward}
            onChange={(e) => setWard(e.target.value)}
          />
        </Field>
        <Field label="Địa chỉ cụ thể (Số nhà, tên đường)">
          <input
            required
            minLength={3}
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

export function DeleteAccountPage() {
  const { user, isAdmin, logout, deleteAccount } = useAuth();
  const { notify } = useShop();
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [deleting, setDeleting] = useState(false);

  const normalized = confirmation.trim().toLowerCase();
  const isConfirmed =
    normalized === "xoa tai khoan" ||
    normalized === "delete" ||
    (Boolean(user?.email) && normalized === user?.email.toLowerCase());

  const handleDelete = async (event: FormEvent) => {
    event.preventDefault();
    if (!isConfirmed) {
      toast.warning("Vui lòng nhập 'XOA TAI KHOAN' hoặc email tài khoản để xác nhận.");
      return;
    }
    if (
      !window.confirm(
        "Bạn có chắc chắn muốn xóa vĩnh viễn tài khoản? Hành động này không thể hoàn tác.",
      )
    ) {
      return;
    }

    setDeleting(true);
    try {
      await deleteAccount({
        current_password: password || null,
        confirmation: confirmation.trim(),
      });
      toast.success("Tài khoản của bạn đã được xóa và thu hồi toàn bộ phiên đăng nhập.");
      navigate("/", { replace: true });
    } catch (cause) {
      toast.error(
        cause instanceof ApiError
          ? cause.message
          : "Không thể xóa tài khoản. Vui lòng kiểm tra lại mật khẩu hoặc xác nhận.",
      );
    } finally {
      setDeleting(false);
    }
  };

  return (
    <>
      <PageHeading
        title="Xóa tài khoản"
        description="Vô hiệu hóa vĩnh viễn tài khoản, ẩn danh thông tin cá nhân và thu hồi toàn bộ phiên đăng nhập."
      />
      {isAdmin ? (
        <div className="workspace-card">
          <p>Tài khoản quản trị viên (ADMIN) không thể tự xóa từ trang này.</p>
        </div>
      ) : (
        <form
          className="workspace-card workspace-form"
          onSubmit={(event) => void handleDelete(event)}
        >
          <p>
            Sau khi xóa tài khoản, bạn sẽ không thể đăng nhập lại. Các đơn hàng
            đã phát sinh vẫn được giữ ở dạng ẩn danh để phục vụ đối soát.
          </p>
          <Field label="Mật khẩu hiện tại (bỏ trống nếu chỉ đăng nhập bằng Google và xác nhận bằng email)">
            <input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Nhập mật khẩu hiện tại"
            />
          </Field>
          <Field label={`Nhập "XOA TAI KHOAN" hoặc "${user?.email ?? ""}" để xác nhận`}>
            <input
              required
              value={confirmation}
              onChange={(e) => setConfirmation(e.target.value)}
              placeholder="XOA TAI KHOAN"
            />
          </Field>
          <div className="actions">
            <button
              type="submit"
              className="btn btn-dark"
              disabled={deleting || !isConfirmed}
            >
              {deleting ? "Đang xóa tài khoản..." : "Xóa vĩnh viễn tài khoản"}
            </button>
          </div>
        </form>
      )}

      <div className="workspace-card workspace-form">
        <h3>Đăng xuất phiên hiện tại</h3>
        <p>Chỉ muốn thoát trên thiết bị này mà không xóa tài khoản?</p>
        <div className="actions">
          <button
            type="button"
            className="btn"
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
