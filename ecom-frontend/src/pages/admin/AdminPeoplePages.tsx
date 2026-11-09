import { useEffect, useState } from "react";
import { Link } from "react-router";
import { adminService, type AdminUserRead, type AdminShopRead, type SellerApplicationRead } from "../../lib/api";
import { useShop } from "../../app/providers/ShopProvider";
import { PageHeading, Pill } from "../../features/marketplace/components/WorkspaceLayout";

export function AdminCustomersPage() {
  const [users, setUsers] = useState<AdminUserRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [q, setQ] = useState("");
  const shop = useShop();

  const loadUsers = () => {
    setLoading(true);
    adminService
      .listUsers()
      .then((data) => setUsers(data))
      .catch(() => setUsers([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadUsers();
  }, []);

  const handleToggleStatus = async (user: AdminUserRead) => {
    const nextStatus = user.status === "active" ? "suspended" : "active";
    const action = nextStatus === "suspended" ? "khóa" : "mở khóa";
    const input = window.prompt(`Nhập lý do ${action} tài khoản ${user.email} (3–500 ký tự):`);
    if (input === null) return;

    const reason = input.trim();
    if (reason.length < 3 || reason.length > 500) {
      shop.notify("Lý do phải có từ 3 đến 500 ký tự.");
      return;
    }

    try {
      await adminService.updateUserStatus(user.id, nextStatus, reason);
      shop.notify(`Đã đổi trạng thái tài khoản ${user.email} sang ${nextStatus}`);
      loadUsers();
    } catch {
      shop.notify("Cập nhật trạng thái thất bại");
    }
  };

  const filtered = users.filter((c) =>
    `${c.full_name} ${c.email}`.toLowerCase().includes(q.toLowerCase()),
  );

  return (
    <>
      <PageHeading
        title="Quản lý người dùng"
        description="Danh sách tài khoản thực tế từ cơ sở dữ liệu."
      />
      <div className="workspace-toolbar">
        <input
          placeholder="Tìm theo tên hoặc email"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
      </div>
      {loading ? (
        <div className="workspace-card"><p>Đang tải dữ liệu từ database...</p></div>
      ) : filtered.length === 0 ? (
        <div className="workspace-card"><p>Chưa có tài khoản người dùng nào trong cơ sở dữ liệu.</p></div>
      ) : (
        <div className="workspace-card table-scroll">
          <table className="workspace-table">
            <thead>
              <tr>
                <th>Họ và tên</th>
                <th>Email</th>
                <th>Trạng thái</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((c) => (
                <tr key={c.id}>
                  <td><strong>{c.full_name}</strong></td>
                  <td>{c.email}</td>
                  <td><Pill status={c.status} /></td>
                  <td>
                    <Link className="mini-link" to={`/admin/customers/${c.id}`}>Xem chi tiết</Link>{" "}
                    <button
                      type="button"
                      onClick={() => handleToggleStatus(c)}
                    >
                      {c.status === "active" ? "Khóa tài khoản" : "Mở khóa"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

export function AdminSellersPage() {
  const [shops, setShops] = useState<AdminShopRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [q, setQ] = useState("");

  const loadShops = () => {
    setLoading(true);
    adminService
      .listShops()
      .then((data) => setShops(data))
      .catch(() => setShops([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadShops();
  }, []);

  const filtered = shops.filter((s) =>
    s.name.toLowerCase().includes(q.toLowerCase()),
  );

  return (
    <>
      <PageHeading
        title="Quản lý gian hàng"
        description="Danh sách các gian hàng đã được đăng ký và lưu trong cơ sở dữ liệu."
      />
      <div className="workspace-toolbar">
        <input
          placeholder="Tìm tên gian hàng"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
      </div>
      {loading ? (
        <div className="workspace-card"><p>Đang tải dữ liệu từ database...</p></div>
      ) : filtered.length === 0 ? (
        <div className="workspace-card"><p>Chưa có gian hàng nào trong cơ sở dữ liệu.</p></div>
      ) : (
        <div className="workspace-card table-scroll">
          <table className="workspace-table">
            <thead>
              <tr>
                <th>Gian hàng</th>
                <th>Slug</th>
                <th>Trạng thái</th>
                <th>ID chủ shop</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((s) => (
                <tr key={s.id}>
                  <td><strong>{s.name}</strong></td>
                  <td>{s.slug}</td>
                  <td><Pill status={s.status} /></td>
                  <td><small>{s.owner_id}</small></td>
                  <td><Link className="mini-link" to={`/admin/sellers/${s.id}`}>Xem chi tiết</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

export function AdminSellerApprovalsPage() {
  const [applications, setApplications] = useState<SellerApplicationRead[]>([]);
  const [loading, setLoading] = useState(true);
  const shop = useShop();

  const loadApplications = () => {
    setLoading(true);
    adminService
      .listPendingSellerApplications()
      .then((data) => setApplications(data))
      .catch(() => setApplications([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadApplications();
  }, []);

  const handleApprove = async (appId: string, shopName: string) => {
    try {
      await adminService.approveSellerApplication(appId);
      shop.notify(`Đã phê duyệt gian hàng "${shopName}"`);
      loadApplications();
    } catch {
      shop.notify("Phê duyệt thất bại");
    }
  };

  const handleReject = async (appId: string) => {
    const reason = window.prompt("Nhập lý do từ chối hồ sơ:") || "Hồ sơ chưa đủ điều kiện";
    try {
      await adminService.rejectSellerApplication(appId, reason);
      shop.notify("Đã từ chối hồ sơ");
      loadApplications();
    } catch {
      shop.notify("Từ chối thất bại");
    }
  };

  return (
    <>
      <PageHeading
        title="Duyệt đăng ký người bán"
        description="Xét duyệt các hồ sơ đăng ký mở gian hàng thực tế từ cơ sở dữ liệu."
      />
      {loading ? (
        <div className="workspace-card"><p>Đang tải hồ sơ chờ duyệt...</p></div>
      ) : applications.length === 0 ? (
        <div className="workspace-card">
          <p>Không có hồ sơ người bán nào đang chờ xét duyệt.</p>
        </div>
      ) : (
        applications.map((a) => (
          <div className="workspace-card" key={a.id}>
            <div className="workspace-row">
              <div>
                <h3>{a.shop_name}</h3>
                <p>Slug: {a.slug} · Loại hình: {a.business_type === "company" ? "Doanh nghiệp" : "Cá nhân"}</p>
              </div>
              <Pill status={a.status} />
            </div>
            <div className="actions">
              <Link className="mini-link" to={`/admin/seller-approvals/${a.id}`}>Xem chi tiết hồ sơ</Link>
              <button
                type="button"
                className="btn btn-dark"
                onClick={() => handleApprove(a.id, a.shop_name)}
              >
                Phê duyệt gian hàng
              </button>
              <button
                type="button"
                onClick={() => handleReject(a.id)}
              >
                Từ chối
              </button>
            </div>
          </div>
        ))
      )}
    </>
  );
}
