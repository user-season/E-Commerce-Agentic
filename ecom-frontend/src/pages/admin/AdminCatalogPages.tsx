import { useEffect, useState } from "react";
import {
  Check,
  Eye,
  FolderTree,
  PackageCheck,
  Search,
  Tag,
  X,
} from "lucide-react";
import { Link } from "react-router";
import {
  adminService,
  catalogService,
  type ProductModerationItem,
} from "../../lib/api";
import { useShop } from "../../app/providers/ShopProvider";
import {
  AdminEmptyState,
  AdminPageHeader,
  AdminStatusBadge,
  shortUuid,
} from "../../features/admin/components/AdminUi";
import { toast } from "../../lib/toast";

export function AdminModerationPage() {
  const [items, setItems] = useState<ProductModerationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const shop = useShop();

  const loadPending = () => {
    setLoading(true);
    adminService
      .listPendingProducts()
      .then((data) => setItems(data))
      .catch(() => {
        setItems([]);
        toast.error("Không thể tải danh sách sản phẩm chờ duyệt.", {
          id: "admin-moderation-load-error",
        });
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadPending();
  }, []);

  const handleModerate = async (
    productId: string,
    decision: "approved" | "rejected",
  ) => {
    const reason =
      decision === "rejected"
        ? window.prompt("Lý do từ chối:") || "Không đáp ứng tiêu chuẩn"
        : undefined;
    try {
      await adminService.moderateProduct(productId, decision, reason);
      shop.notify(
        `Đã ${decision === "approved" ? "phê duyệt" : "từ chối"} sản phẩm`,
      );
      loadPending();
    } catch {
      shop.notify("Kiểm duyệt thất bại");
    }
  };

  return (
    <div className="adm-page">
      <AdminPageHeader
        eyebrow="KIỂM DUYỆT HÀNG HÓA"
        title="Kiểm duyệt sản phẩm"
        count={items.length}
        countTone={items.length > 0 ? "warn" : "default"}
        description="Kiểm tra nội dung, hình ảnh và biến thể trước khi cho phép sản phẩm hiển thị trên sàn."
      />

      {loading ? (
        <div className="adm-card adm-card-pad" role="status">
          <p className="adm-subtitle" style={{ margin: 0 }}>
            Đang tải danh sách chờ duyệt từ database...
          </p>
        </div>
      ) : items.length === 0 ? (
        <AdminEmptyState
          icon={<PackageCheck size={22} />}
          title="Hàng đợi kiểm duyệt trống"
          description="Không có sản phẩm nào đang chờ kiểm duyệt."
        />
      ) : (
        <section className="adm-card">
          <div className="adm-table-wrap">
            <table className="adm-table">
              <thead>
                <tr>
                  <th>Sản phẩm</th>
                  <th>Slug</th>
                  <th>Shop ID</th>
                  <th>Trạng thái</th>
                  <th className="actions-col">Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {items.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <div className="adm-entity-meta">
                        <strong>{p.name}</strong>
                        <small>{shortUuid(p.id)}</small>
                      </div>
                    </td>
                    <td>
                      <code className="adm-mono">{p.slug}</code>
                    </td>
                    <td>
                      <code className="adm-mono" title={p.shop_id}>
                        {shortUuid(p.shop_id)}
                      </code>
                    </td>
                    <td>
                      <AdminStatusBadge status={p.status} />
                    </td>
                    <td className="actions-col">
                      <div className="adm-row-actions">
                        <Link
                          className="adm-btn adm-btn-sm"
                          to={`/admin/moderation/${p.id}`}
                        >
                          <Eye size={13} />
                          Xem chi tiết
                        </Link>
                        <button
                          type="button"
                          className="adm-btn adm-btn-sm adm-btn-success"
                          onClick={() => handleModerate(p.id, "approved")}
                        >
                          <Check size={13} />
                          Phê duyệt
                        </button>
                        <button
                          type="button"
                          className="adm-btn adm-btn-sm adm-btn-danger"
                          onClick={() => handleModerate(p.id, "rejected")}
                        >
                          <X size={13} />
                          Từ chối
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
export function AdminCatalogPage() {
  const [categories, setCategories] = useState<string[]>([]);
  const [brands, setBrands] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");

  useEffect(() => {
    Promise.allSettled([
      catalogService.listCategories(),
      catalogService.listBrands(),
    ]).then(([catRes, brandRes]) => {
      if (catRes.status === "fulfilled" && Array.isArray(catRes.value)) {
        setCategories(catRes.value.map((c) => c.name));
      }
      if (brandRes.status === "fulfilled" && Array.isArray(brandRes.value)) {
        setBrands(brandRes.value.map((b) => b.name));
      }
      if (catRes.status === "rejected" || brandRes.status === "rejected") {
        toast.error("Không thể tải đầy đủ danh mục và thương hiệu.", {
          id: "admin-catalog-load-error",
        });
      }
      setLoading(false);
    });
  }, []);

  const term = query.trim().toLowerCase();
  const filteredCategories = term
    ? categories.filter((c) => c.toLowerCase().includes(term))
    : categories;
  const filteredBrands = term
    ? brands.filter((b) => b.toLowerCase().includes(term))
    : brands;

  return (
    <div className="adm-page">
      <AdminPageHeader
        eyebrow="PHÂN LOẠI SẢN PHẨM"
        title="Danh mục & Thương hiệu"
        description="Dữ liệu danh mục ngành hàng và thương hiệu đang được đồng bộ từ cơ sở dữ liệu."
      />

      <div className="adm-toolbar">
        <div className="adm-search-box">
          <Search size={15} />
          <input
            placeholder="Lọc nhanh danh mục hoặc thương hiệu..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Lọc danh mục hoặc thương hiệu"
          />
        </div>
        <div className="adm-summary-strip">
          <span className="adm-summary-pill">
            Danh mục <strong>{categories.length}</strong>
          </span>
          <span className="adm-summary-pill">
            Thương hiệu <strong>{brands.length}</strong>
          </span>
        </div>
      </div>

      {loading ? (
        <div className="adm-card adm-card-pad" role="status">
          <p className="adm-subtitle" style={{ margin: 0 }}>
            Đang tải dữ liệu từ database...
          </p>
        </div>
      ) : (
        <div className="adm-split-grid">
          <section className="adm-card">
            <div className="adm-card-head">
              <h3>
                <FolderTree size={16} />
                Danh mục ({filteredCategories.length})
              </h3>
            </div>
            {filteredCategories.length === 0 ? (
              <div className="adm-card-pad">
                <p className="adm-subtitle" style={{ margin: 0 }}>
                  Chưa có danh mục nào phù hợp.
                </p>
              </div>
            ) : (
              <div className="adm-chip-list">
                {filteredCategories.map((c, idx) => (
                  <span className="adm-catalog-chip" key={c}>
                    <span className="adm-catalog-index">
                      {String(idx + 1).padStart(2, "0")}
                    </span>
                    {c}
                  </span>
                ))}
              </div>
            )}
          </section>

          <section className="adm-card">
            <div className="adm-card-head">
              <h3>
                <Tag size={16} />
                Thương hiệu ({filteredBrands.length})
              </h3>
            </div>
            {filteredBrands.length === 0 ? (
              <div className="adm-card-pad">
                <p className="adm-subtitle" style={{ margin: 0 }}>
                  Chưa có thương hiệu nào phù hợp.
                </p>
              </div>
            ) : (
              <div className="adm-chip-list">
                {filteredBrands.map((b, idx) => (
                  <span className="adm-catalog-chip" key={b}>
                    <span className="adm-catalog-index">
                      {String(idx + 1).padStart(2, "0")}
                    </span>
                    {b}
                  </span>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
