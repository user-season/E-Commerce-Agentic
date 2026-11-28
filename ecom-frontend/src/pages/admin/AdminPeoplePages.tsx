import { useEffect, useState } from "react";
import {
  Building2,
  Check,
  ClipboardCheck,
  Eye,
  Lock,
  Search,
  Store,
  Unlock,
  UserRound,
  Users,
  X,
} from "lucide-react";
import { Link } from "react-router";
import {
  adminService,
  type AdminUserRead,
  type AdminShopRead,
  type SellerApplicationRead,
} from "../../lib/api";
import { useShop } from "../../app/providers/ShopProvider";
import {
  AdminEmptyState,
  AdminPageHeader,
  AdminStatusBadge,
  initials,
  shortUuid,
} from "../../features/admin/components/AdminUi";
import { toast } from "../../lib/toast";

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
      .catch(() => {
        setUsers([]);
        toast.error("Không thể tải danh sách người dùng.", {
          id: "admin-users-load-error",
        });
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadUsers();
  }, []);

  const handleToggleStatus = async (user: AdminUserRead) => {
    const nextStatus = user.status === "active" ? "suspended" : "active";
    const action = nextStatus === "suspended" ? "khóa" : "mở khóa";
    const input = window.prompt(
      `Nhập lý do ${action} tài khoản ${user.email} (3–500 ký tự):`,
    );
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
  const activeCount = users.filter((u) => u.status === "active").length;
  const suspendedCount = users.filter((u) => u.status === "suspended").length;

  return (
    <div className="adm-page">
      <AdminPageHeader
        eyebrow="QUẢN LÝ NGƯỜI DÙNG"
        title="Khách hàng & Tài khoản"
        count={users.length}
        description="Tra cứu tài khoản, xem hồ sơ hoạt động và điều chỉnh trạng thái truy cập kèm nhật ký kiểm toán."
      />

      <div className="adm-toolbar">
        <div className="adm-search-box">
          <Search size={15} />
          <input
            placeholder="Tìm theo họ tên hoặc email..."
            value={q}
            onChange={(e) => setQ(e.target.value)}
            aria-label="Tìm người dùng theo tên hoặc email"
          />
        </div>
        <div className="adm-summary-strip">
          <span className="adm-summary-pill">
            Hoạt động <strong>{activeCount}</strong>
          </span>
          <span className="adm-summary-pill">
            Đã khóa <strong>{suspendedCount}</strong>
          </span>
        </div>
      </div>

      {loading ? (
        <div className="adm-card adm-card-pad" role="status">
          <p className="adm-subtitle" style={{ margin: 0 }}>
            Đang tải dữ liệu từ database...
          </p>
        </div>
      ) : filtered.length === 0 ? (
        <AdminEmptyState
          icon={<Users size={22} />}
          title={q ? "Không tìm thấy người dùng phù hợp" : "Chưa có tài khoản người dùng nào"}
          description={
            q
              ? `Không có tài khoản nào khớp với từ khóa "${q}".`
              : "Chưa có tài khoản người dùng nào trong cơ sở dữ liệu."
          }
        />
      ) : (
        <section className="adm-card">
          <div className="adm-table-wrap">
            <table className="adm-table">
              <thead>
                <tr>
                  <th>Người dùng</th>
                  <th>Email</th>
                  <th>Trạng thái</th>
                  <th className="actions-col">Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <div className="adm-entity-cell">
                        <span className="adm-entity-avatar" aria-hidden="true">
                          {initials(c.full_name, "ND")}
                        </span>
                        <div className="adm-entity-meta">
                          <strong>{c.full_name}</strong>
                          <small>{shortUuid(c.id)}</small>
                        </div>
                      </div>
                    </td>
                    <td>{c.email}</td>
                    <td>
                      <AdminStatusBadge status={c.status} />
                    </td>
                    <td className="actions-col">
                      <div className="adm-row-actions">
                        <Link
                          className="adm-btn adm-btn-sm"
                          to={`/admin/customers/${c.id}`}
                        >
                          <Eye size={13} />
                          Xem chi tiết
                        </Link>
                        <button
                          type="button"
                          className={`adm-btn adm-btn-sm ${
                            c.status === "active" ? "adm-btn-danger" : "adm-btn-success"
                          }`}
                          onClick={() => handleToggleStatus(c)}
                        >
                          {c.status === "active" ? (
                            <>
                              <Lock size={13} />
                              Khóa tài khoản
                            </>
                          ) : (
                            <>
                              <Unlock size={13} />
                              Mở khóa
                            </>
                          )}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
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
      .catch(() => {
        setShops([]);
        toast.error("Không thể tải danh sách gian hàng.", {
          id: "admin-shops-load-error",
        });
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadShops();
  }, []);

  const filtered = shops.filter((s) =>
    `${s.name} ${s.slug}`.toLowerCase().includes(q.toLowerCase()),
  );
  const activeCount = shops.filter((s) => s.status === "active").length;

  return (
    <div className="adm-page">
      <AdminPageHeader
        eyebrow="HỆ SINH THÁI NGƯỜI BÁN"
        title="Quản lý gian hàng"
        count={shops.length}
        description="Danh sách các gian hàng đã được đăng ký và đang vận hành trên sàn NAOH."
      />

      <div className="adm-toolbar">
        <div className="adm-search-box">
          <Search size={15} />
          <input
            placeholder="Tìm theo tên gian hàng hoặc slug..."
            value={q}
            onChange={(e) => setQ(e.target.value)}
            aria-label="Tìm tên gian hàng"
          />
        </div>
        <div className="adm-summary-strip">
          <span className="adm-summary-pill">
            Đang hoạt động <strong>{activeCount}</strong>
          </span>
          <span className="adm-summary-pill">
            Khác <strong>{shops.length - activeCount}</strong>
          </span>
        </div>
      </div>

      {loading ? (
        <div className="adm-card adm-card-pad" role="status">
          <p className="adm-subtitle" style={{ margin: 0 }}>
            Đang tải dữ liệu từ database...
          </p>
        </div>
      ) : filtered.length === 0 ? (
        <AdminEmptyState
          icon={<Store size={22} />}
          title={q ? "Không tìm thấy gian hàng phù hợp" : "Chưa có gian hàng nào"}
          description={
            q
              ? `Không có gian hàng nào khớp với "${q}".`
              : "Chưa có gian hàng nào trong cơ sở dữ liệu."
          }
        />
      ) : (
        <section className="adm-card">
          <div className="adm-table-wrap">
            <table className="adm-table">
              <thead>
                <tr>
                  <th>Gian hàng</th>
                  <th>Đường dẫn (Slug)</th>
                  <th>Trạng thái</th>
                  <th>ID chủ shop</th>
                  <th className="actions-col">Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((s) => (
                  <tr key={s.id}>
                    <td>
                      <div className="adm-entity-cell">
                        <span className="adm-entity-avatar shop" aria-hidden="true">
                          {initials(s.name, "SH")}
                        </span>
                        <div className="adm-entity-meta">
                          <strong>{s.name}</strong>
                          <small>{shortUuid(s.id)}</small>
                        </div>
                      </div>
                    </td>
                    <td>
                      <code className="adm-mono">/{s.slug}</code>
                    </td>
                    <td>
                      <AdminStatusBadge status={s.status} />
                    </td>
                    <td>
                      <code className="adm-mono" title={s.owner_id}>
                        {shortUuid(s.owner_id)}
                      </code>
                    </td>
                    <td className="actions-col">
                      <Link
                        className="adm-btn adm-btn-sm"
                        to={`/admin/sellers/${s.id}`}
                      >
                        <Eye size={13} />
                        Xem chi tiết
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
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
      .catch(() => {
        setApplications([]);
        toast.error("Không thể tải hồ sơ chờ duyệt.", {
          id: "admin-approvals-load-error",
        });
      })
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
    const reason =
      window.prompt("Nhập lý do từ chối hồ sơ:") || "Hồ sơ chưa đủ điều kiện";
    try {
      await adminService.rejectSellerApplication(appId, reason);
      shop.notify("Đã từ chối hồ sơ");
      loadApplications();
    } catch {
      shop.notify("Từ chối thất bại");
    }
  };

  return (
    <div className="adm-page">
      <AdminPageHeader
        eyebrow="HÀNG ĐỢI XÉT DUYỆT"
        title="Duyệt đăng ký người bán"
        count={applications.length}
        countTone={applications.length > 0 ? "warn" : "default"}
        description="Xét duyệt các hồ sơ đăng ký mở gian hàng mới và cấp quyền người bán."
      />

      {loading ? (
        <div className="adm-card adm-card-pad" role="status">
          <p className="adm-subtitle" style={{ margin: 0 }}>
            Đang tải hồ sơ chờ duyệt...
          </p>
        </div>
      ) : applications.length === 0 ? (
        <AdminEmptyState
          icon={<ClipboardCheck size={22} />}
          title="Không có hồ sơ chờ xét duyệt"
          description="Tất cả hồ sơ đăng ký mở gian hàng đã được xử lý."
        />
      ) : (
        <div className="adm-approval-list">
          {applications.map((a) => (
            <article className="adm-approval-card" key={a.id}>
              <div className="adm-approval-top">
                <div>
                  <h3>{a.shop_name}</h3>
                  <div className="adm-approval-meta">
                    <code className="adm-mono">/{a.slug}</code>
                    <span className="adm-badge neutral">
                      {a.business_type === "company" ? (
                        <>
                          <Building2 size={12} /> Doanh nghiệp
                        </>
                      ) : (
                        <>
                          <UserRound size={12} /> Cá nhân
                        </>
                      )}
                    </span>
                  </div>
                </div>
                <AdminStatusBadge status={a.status} />
              </div>

              {a.created_at && (
                <div style={{ fontSize: 12, color: "#64748b" }}>
                  Gửi lúc: {new Date(a.created_at).toLocaleString("vi-VN")}
                </div>
              )}

              <div className="adm-approval-actions">
                <Link
                  className="adm-btn adm-btn-sm"
                  to={`/admin/seller-approvals/${a.id}`}
                >
                  <Eye size={13} />
                  Xem chi tiết hồ sơ
                </Link>
                <button
                  type="button"
                  className="adm-btn adm-btn-sm adm-btn-success"
                  onClick={() => handleApprove(a.id, a.shop_name)}
                >
                  <Check size={13} />
                  Phê duyệt gian hàng
                </button>
                <button
                  type="button"
                  className="adm-btn adm-btn-sm adm-btn-danger"
                  onClick={() => handleReject(a.id)}
                >
                  <X size={13} />
                  Từ chối
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
