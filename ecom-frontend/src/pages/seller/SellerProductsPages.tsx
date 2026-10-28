import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { useMarketplace } from "../../app/providers/MarketplaceProvider";
import { useShop } from "../../app/providers/ShopProvider";
import { sellerService, type ShopRead } from "../../lib/api";
import { type Product, vnd } from "../../data/store";
import { PageHeading, Pill, Field } from "../../features/marketplace/components/WorkspaceLayout";

export function SellerProductsPage() {
  const m = useMarketplace();
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [loadingShops, setLoadingShops] = useState(true);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");

  useEffect(() => {
    sellerService
      .getMyShops()
      .then((data) => setShops(data))
      .catch(() => setShops([]))
      .finally(() => setLoadingShops(false));
  }, []);

  const activeShop = shops[0];
  const visible = m.products.filter(
    (p) =>
      (!activeShop || p.sellerId === activeShop.id) &&
      `${p.name} ${p.category}`.toLowerCase().includes(query.toLowerCase()) &&
      (status === "all" || m.productStatuses[p.id] === status),
  );

  return (
    <>
      <PageHeading
        title="Quản lý sản phẩm"
        description="Danh sách sản phẩm thuộc gian hàng của bạn trong cơ sở dữ liệu."
        action={
          activeShop ? (
            <Link className="btn btn-dark" to="/seller/products/new">
              + Sản phẩm mới
            </Link>
          ) : undefined
        }
      />

      {loadingShops ? (
        <div className="workspace-card"><p>Đang kiểm tra thông tin gian hàng...</p></div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <h3>Bạn chưa sở hữu gian hàng</h3>
          <p>Cần có gian hàng được phê duyệt để quản lý và đăng tải sản phẩm.</p>
          <div className="actions" style={{ marginTop: 12 }}>
            <Link className="btn btn-dark" to="/seller/register">
              Đăng ký mở gian hàng →
            </Link>
          </div>
        </div>
      ) : (
        <>
          <div className="workspace-toolbar">
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Tìm sản phẩm theo tên, danh mục..."
            />
            <select value={status} onChange={(e) => setStatus(e.target.value)}>
              {[
                ["all", "Tất cả trạng thái"],
                ["published", "Đang bán"],
                ["draft", "Bản nháp"],
                ["pending", "Chờ duyệt"],
                ["rejected", "Bị từ chối"],
                ["hidden", "Đang ẩn"],
              ].map(([val, label]) => (
                <option value={val} key={val}>
                  {label}
                </option>
              ))}
            </select>
          </div>

          {visible.length === 0 ? (
            <div className="workspace-card">
              <p>Chưa có sản phẩm nào trong cửa hàng của bạn.</p>
              <div className="actions" style={{ marginTop: 14 }}>
                <Link className="btn btn-dark" to="/seller/products/new">
                  + Thêm sản phẩm đầu tiên
                </Link>
              </div>
            </div>
          ) : (
            <div className="workspace-card table-scroll">
              <table className="workspace-table">
                <thead>
                  <tr>
                    <th>Sản phẩm</th>
                    <th>Giá bán</th>
                    <th>Tồn kho</th>
                    <th>Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {visible.map((p) => (
                    <tr key={p.id}>
                      <td>
                        <div className="table-product">
                          <img src={p.image} alt={p.name} />
                          <span>
                            <b>{p.name}</b>
                            <small>{p.category || "Chưa phân loại"}</small>
                          </span>
                        </div>
                      </td>
                      <td>{vnd(p.price)}</td>
                      <td>{p.variants.reduce((n, v) => n + v.stock, 0)}</td>
                      <td>
                        <Pill status={m.productStatuses[p.id] || "published"} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </>
  );
}

const formDefaults = {
  name: "",
  category: "",
  brand: "",
  description: "",
  image: "",
  price: "100000",
  stock: "10",
};

export function SellerProductFormPage() {
  const { id } = useParams();
  const m = useMarketplace();
  const s = useShop();
  const navigate = useNavigate();

  const product = m.products.find((p) => String(p.id) === String(id));
  const [form, setForm] = useState(() =>
    product
      ? {
          name: product.name,
          category: product.category,
          brand: product.brand,
          description: product.description,
          image: product.image,
          price: String(product.price),
          stock: String(product.variants[0]?.stock || 0),
        }
      : formDefaults,
  );
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!form.name.trim() || Number(form.price) <= 0 || Number(form.stock) < 0) {
      return s.notify("Vui lòng điền đúng giá bán và tồn kho");
    }
    setSubmitting(true);
    const newId = product?.id ?? `prod-${Date.now()}`;
    const newProduct: Product = {
      id: newId,
      slug: form.name.toLowerCase().replace(/[^a-z0-9]/g, "-"),
      name: form.name.trim(),
      category: form.category || m.categories[0] || "Khác",
      brand: form.brand.trim() || "NAOH",
      image: form.image || "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=800&q=85",
      gallery: form.image ? [form.image] : [],
      price: Number(form.price),
      rating: 5,
      reviews: 0,
      createdAt: new Date().toISOString(),
      sellerId: "my-shop",
      description: form.description,
      highlights: [],
      specifications: [],
      variants: [{ id: "standard", label: "Tiêu chuẩn", priceDelta: 0, stock: Number(form.stock) }],
    };

    m.setProducts((prev) => (product ? prev.map((p) => (p.id === product.id ? newProduct : p)) : [newProduct, ...prev]));
    s.notify("Đã lưu thông tin sản phẩm");
    navigate("/seller/products");
  };

  return (
    <>
      <PageHeading
        title={product ? "Chỉnh sửa sản phẩm" : "Tạo sản phẩm mới"}
        description="Cấu hình thông tin sản phẩm, hình ảnh và tồn kho."
      />
      <form className="workspace-card workspace-form" onSubmit={handleSubmit}>
        <Field label="Tên sản phẩm">
          <input
            required
            placeholder="Nhập tên sản phẩm..."
            value={form.name}
            onChange={(e) => setForm((v) => ({ ...v, name: e.target.value }))}
          />
        </Field>
        <div className="form-two">
          <Field label="Danh mục">
            <select
              value={form.category}
              onChange={(e) => setForm((v) => ({ ...v, category: e.target.value }))}
            >
              <option value="">-- Chọn danh mục --</option>
              {m.categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Thương hiệu">
            <input
              placeholder="Nhập thương hiệu..."
              value={form.brand}
              onChange={(e) => setForm((v) => ({ ...v, brand: e.target.value }))}
            />
          </Field>
        </div>
        <Field label="Mô tả sản phẩm">
          <textarea
            rows={4}
            placeholder="Mô tả tính năng, công dụng..."
            value={form.description}
            onChange={(e) => setForm((v) => ({ ...v, description: e.target.value }))}
          />
        </Field>
        <Field label="URL hình ảnh sản phẩm">
          <input
            placeholder="https://images.unsplash.com/..."
            value={form.image}
            onChange={(e) => setForm((v) => ({ ...v, image: e.target.value }))}
          />
        </Field>
        <div className="form-two">
          <Field label="Giá bán (VND)">
            <input
              type="number"
              min={1}
              required
              value={form.price}
              onChange={(e) => setForm((v) => ({ ...v, price: e.target.value }))}
            />
          </Field>
          <Field label="Tồn kho">
            <input
              type="number"
              min={0}
              required
              value={form.stock}
              onChange={(e) => setForm((v) => ({ ...v, stock: e.target.value }))}
            />
          </Field>
        </div>
        <div className="actions">
          <button type="submit" className="btn btn-dark" disabled={submitting}>
            {submitting ? "Đang lưu..." : "Lưu sản phẩm"}
          </button>
          <Link to="/seller/products">Hủy</Link>
        </div>
      </form>
    </>
  );
}
