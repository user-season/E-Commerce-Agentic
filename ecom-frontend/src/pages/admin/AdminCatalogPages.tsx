import { useEffect, useState } from "react";
import { Link } from "react-router";
import { adminService, catalogService, type ProductModerationItem } from "../../lib/api";
import { useShop } from "../../app/providers/ShopProvider";
import { PageHeading, Pill } from "../../features/marketplace/components/WorkspaceLayout";

export function AdminModerationPage() {
  const [items, setItems] = useState<ProductModerationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const shop = useShop();

  const loadPending = () => {
    setLoading(true);
    adminService
      .listPendingProducts()
      .then((data) => setItems(data))
      .catch(() => setItems([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadPending();
  }, []);

  const handleModerate = async (productId: string, decision: "approved" | "rejected") => {
    const reason = decision === "rejected" ? window.prompt("Lý do từ chối:") || "Không đáp ứng tiêu chuẩn" : undefined;
    try {
      await adminService.moderateProduct(productId, decision, reason);
      shop.notify(`Đã ${decision === "approved" ? "phê duyệt" : "từ chối"} sản phẩm`);
      loadPending();
    } catch {
      shop.notify("Kiểm duyệt thất bại");
    }
  };

  return (
    <>
      <PageHeading
        title="Kiểm duyệt sản phẩm"
        description="Duyệt hoặc từ chối các sản phẩm người bán đã gửi lên hệ thống."
      />
      {loading ? (
        <div className="workspace-card"><p>Đang tải danh sách chờ duyệt từ database...</p></div>
      ) : items.length === 0 ? (
        <div className="workspace-card">
          <p>Không có sản phẩm nào đang chờ kiểm duyệt.</p>
        </div>
      ) : (
        <div className="workspace-card table-scroll">
          <table className="workspace-table">
            <thead>
              <tr>
                <th>Tên sản phẩm</th>
                <th>Slug</th>
                <th>Shop ID</th>
                <th>Trạng thái</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {items.map((p) => (
                <tr key={p.id}>
                  <td><strong>{p.name}</strong></td>
                  <td>{p.slug}</td>
                  <td><small>{p.shop_id}</small></td>
                  <td><Pill status={p.status} /></td>
                  <td>
                    <div className="actions">
                      <Link className="mini-link" to={`/admin/moderation/${p.id}`}>Xem chi tiết</Link>
                      <button
                        type="button"
                        className="btn btn-dark"
                        onClick={() => handleModerate(p.id, "approved")}
                      >
                        Phê duyệt
                      </button>
                      <button
                        type="button"
                        onClick={() => handleModerate(p.id, "rejected")}
                      >
                        Từ chối
                      </button>
                    </div>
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

export function AdminCatalogPage() {
  const [categories, setCategories] = useState<string[]>([]);
  const [brands, setBrands] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);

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
      setLoading(false);
    });
  }, []);

  return (
    <>
      <PageHeading
        title="Danh mục & thương hiệu"
        description="Dữ liệu danh mục và thương hiệu được đồng bộ từ cơ sở dữ liệu."
      />
      {loading ? (
        <div className="workspace-card"><p>Đang tải dữ liệu từ database...</p></div>
      ) : (
        <div className="address-grid">
          <div className="workspace-card workspace-form">
            <h3>Danh mục ({categories.length})</h3>
            {categories.length === 0 ? (
              <p>Chưa có danh mục nào trong cơ sở dữ liệu.</p>
            ) : (
              categories.map((c) => (
                <div className="workspace-row" key={c}>
                  <span>{c}</span>
                </div>
              ))
            )}
          </div>
          <div className="workspace-card workspace-form">
            <h3>Thương hiệu ({brands.length})</h3>
            {brands.length === 0 ? (
              <p>Chưa có thương hiệu nào trong cơ sở dữ liệu.</p>
            ) : (
              brands.map((b) => (
                <div className="workspace-row" key={b}>
                  <span>{b}</span>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </>
  );
}

export function AdminReviewReportsPage() {
  return (
    <>
      <PageHeading
        title="Kiểm duyệt đánh giá"
        description="Xem nhận xét và xử lý vi phạm nội dung."
      />
      <div className="workspace-card">
        <p>Không có báo cáo đánh giá vi phạm nào cần xử lý.</p>
      </div>
    </>
  );
}
