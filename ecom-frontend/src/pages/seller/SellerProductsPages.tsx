import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { sellerService, type ShopRead } from "../../lib/api";
import { listBrands, listCategories, type BrandRead, type CategoryRead } from "../../lib/api/services/catalogService";
import {
  addSellerImage,
  addSellerVariant,
  adjustSellerStock,
  createSellerDraft,
  deleteSellerImage,
  editableProduct,
  getSellerProduct,
  listSellerProducts,
  parseVariantInput,
  parseVariantUpdateInput,
  SavedButRefreshFailed,
  saveSellerMetadata,
  submitSellerProduct,
  submittableProduct,
  updateSellerVariant,
  type SellerProduct,
  type SellerProductDetail,
  type SellerVariant,
  type UpdateSellerVariant,
} from "../../lib/api/services/sellerProductsService";
import { vnd } from "../../data/store";
import { PageHeading, Field } from "../../features/marketplace/components/WorkspaceLayout";
import { toast } from "../../lib/toast";

const statusNames: Record<string, string> = { draft: "Bản nháp", pending: "Chờ duyệt", rejected: "Bị từ chối", approved: "Đã duyệt", archived: "Đã lưu trữ" };
const errorText = (error: unknown) => error instanceof Error ? error.message : "Không thể kết nối máy chủ. Vui lòng thử tải lại.";

export function SellerProductsPage() {
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [shopId, setShopId] = useState("");
  const [products, setProducts] = useState<SellerProduct[]>([]);
  const [loading, setLoading] = useState(true);
  const [shopsLoaded, setShopsLoaded] = useState(false);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let ignore = false;
    sellerService.getMyShops().then((items) => {
      if (ignore) return;
      setShops(items);
      setShopId((current) => items.some((shop) => shop.id === current) ? current : items[0]?.id || "");
      setShopsLoaded(true);
    }).catch((e: unknown) => {
      if (!ignore) {
        const message = errorText(e);
        setError(message);
        toast.error(message, { id: "seller-products-shops-error" });
        setLoading(false);
      }
    });
    return () => { ignore = true; };
  }, [reload]);

  useEffect(() => {
    if (!shopsLoaded) return;
    if (!shopId) { setLoading(false); return; }
    let ignore = false;
    setLoading(true);
    setError("");
    setProducts([]);
    listSellerProducts(shopId).then((items) => { if (!ignore) setProducts(items); })
      .catch((e: unknown) => {
        if (!ignore) {
          const message = errorText(e);
          setError(message);
          toast.error(message, { id: "seller-products-load-error" });
        }
      })
      .finally(() => { if (!ignore) setLoading(false); });
    return () => { ignore = true; };
  }, [shopId, shopsLoaded, reload]);

  const visible = products.filter((product) => product.name.toLowerCase().includes(query.toLowerCase()) && (status === "all" || product.status === status));
  return <>
    <PageHeading title="Quản lý sản phẩm" description="Danh sách riêng của gian hàng, bao gồm bản nháp, chờ duyệt và bị từ chối. Dữ liệu được tải từ máy chủ." action={shopId ? <Link className="btn btn-dark" to="/seller/products/new">+ Sản phẩm mới</Link> : undefined} />
    {error ? <div className="workspace-card" role="alert"><p>{error}</p><button className="btn" onClick={() => setReload((value) => value + 1)}>Tải lại</button></div>
      : loading ? <div className="workspace-card" role="status">Đang tải sản phẩm và gian hàng...</div>
      : shops.length === 0 ? <div className="workspace-card"><p>Bạn chưa có gian hàng. Cần được duyệt trước khi tạo sản phẩm.</p><Link to="/seller/register">Đăng ký mở gian hàng</Link></div>
      : <>
        <div className="workspace-toolbar">
          <select aria-label="Gian hàng" value={shopId} onChange={(e) => setShopId(e.target.value)}>{shops.map((shop) => <option key={shop.id} value={shop.id}>{shop.name}</option>)}</select>
          <input aria-label="Tìm sản phẩm" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Tìm sản phẩm theo tên..." />
          <select aria-label="Trạng thái" value={status} onChange={(e) => setStatus(e.target.value)}><option value="all">Tất cả trạng thái</option>{Object.entries(statusNames).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>
          <button className="btn" onClick={() => setReload((value) => value + 1)}>Làm mới</button>
        </div>
        <div className="workspace-card table-scroll">{visible.length === 0 ? <p>Không có sản phẩm phù hợp.</p> : <table className="workspace-table"><thead><tr><th>Sản phẩm</th><th>Trạng thái</th><th>Thao tác</th></tr></thead><tbody>{visible.map((product) => <tr key={product.id}><td><b>{product.name}</b><small style={{ display: "block" }}>{product.slug}</small></td><td>{statusNames[product.status] || product.status}</td><td><Link to={`/seller/products/${product.id}/edit`}>{editableProduct(product) ? "Chi tiết / chỉnh sửa" : "Xem chi tiết / tồn kho"}</Link></td></tr>)}</tbody></table>}</div>
      </>}
  </>;
}

export function SellerProductFormPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const lock = useRef(false);
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [categories, setCategories] = useState<CategoryRead[]>([]);
  const [brands, setBrands] = useState<BrandRead[]>([]);
  const [product, setProduct] = useState<SellerProductDetail | null>(null);
  const [form, setForm] = useState({ shop_id: "", category_id: "", brand_id: "", name: "", slug: "", description: "" });
  const [variant, setVariant] = useState({ sku: "", price: "", stock: "0", attributes: "{}" });
  const [imageUrl, setImageUrl] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [stale, setStale] = useState(false);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let ignore = false;
    setLoading(true);
    setLoadError("");
    setProduct(null);
    Promise.all([sellerService.getMyShops(), listCategories(), listBrands(), id ? getSellerProduct(id) : Promise.resolve(null)])
      .then(([shopItems, categoryItems, brandItems, saved]) => {
        if (ignore) return;
        setShops(shopItems); setCategories(categoryItems); setBrands(brandItems); setProduct(saved); setStale(false);
        setForm(saved ? { shop_id: saved.shop_id, category_id: saved.category_id, brand_id: saved.brand_id || "", name: saved.name, slug: saved.slug, description: saved.description || "" } : { shop_id: shopItems.find((shop) => shop.status === "active")?.id || "", category_id: "", brand_id: "", name: "", slug: "", description: "" });
      }).catch((e: unknown) => {
        if (!ignore) {
          const message = errorText(e);
          setLoadError(message);
          toast.error(message, { id: "seller-product-form-load-error" });
        }
      })
      .finally(() => { if (!ignore) setLoading(false); });
    return () => { ignore = true; };
  }, [id, reload]);

  const editable = !product || editableProduct(product);
  const submittable = Boolean(product && submittableProduct(product));
  const isApproved = product?.status === "approved";
  const disabled = busy || stale;
  const confirmRemoderationIfNeeded = () => {
    if (!isApproved) return true;
    return window.confirm(
      "Sản phẩm đang hiển thị (Đã duyệt). Lưu thay đổi này sẽ chuyển sản phẩm về trạng thái Chờ duyệt để Admin kiểm duyệt lại. Tiếp tục?",
    );
  };
  const refresh = async (productId: string) => {
    try {
      const saved = await getSellerProduct(productId);
      setProduct(saved); setStale(false);
      return saved;
    } catch {
      setStale(true);
      throw new Error("Chưa tải lại được chi tiết từ máy chủ. Dữ liệu trên màn hình có thể cũ; hãy tải lại trước thao tác tiếp theo.");
    }
  };
  // A committed write remains successful if its subsequent GET fails. Do not suggest resending it.
  const mutate = async (operation: () => Promise<SellerProductDetail | void>, success: string, onSaved?: () => void) => {
    if (!id || lock.current || stale) return;
    lock.current = true; setBusy(true);
    try {
      const saved = await operation();
      onSaved?.(); toast.success(success);
      // Product services already refreshed after committing the write. Only stock
      // operations return void and need a detail GET at this layer.
      if (saved) { setProduct(saved); setStale(false); }
      else { try { await refresh(id); } catch (e) { toast.warning(errorText(e)); } }
    } catch (e) {
      if (e instanceof SavedButRefreshFailed) {
        onSaved?.(); toast.success(success); setStale(true); toast.warning(errorText(e));
      } else {
        let errMessage = errorText(e);
        try { await refresh(id); } catch (refreshError) { errMessage = `${errMessage} ${errorText(refreshError)}`; }
        toast.error(errMessage);
      }
    } finally { lock.current = false; setBusy(false); }
  };

  const saveMetadata = async (event: FormEvent) => {
    event.preventDefault();
    if (lock.current || stale || !editable) return;
    if (id) {
      if (product) {
        if (!confirmRemoderationIfNeeded()) return;
        await mutate(
          () => saveSellerMetadata(product, form.name, form.description.trim()),
          isApproved
            ? "Đã lưu thay đổi và chuyển sản phẩm sang Chờ duyệt."
            : "Đã lưu tên và mô tả trên máy chủ.",
        );
      }
      return;
    }
    lock.current = true; setBusy(true);
    try {
      const saved = await createSellerDraft({ ...form, name: form.name.trim(), description: form.description.trim() || null, brand_id: form.brand_id || null });
      // The server UUID immediately lives in the URL. Later SKU/image failures cannot create another draft.
      navigate(`/seller/products/${saved.id}/edit`, { replace: true });
      toast.success("Đã tạo bản nháp trên máy chủ. Tiếp tục thêm SKU và ảnh bên dưới; bản nháp vẫn tồn tại nếu thao tác sau thất bại.");
    } catch (e) { toast.error(errorText(e)); }
    finally { lock.current = false; setBusy(false); }
  };
  const saveVariant = (event: FormEvent) => {
    event.preventDefault();
    let payload;
    try { payload = parseVariantInput(variant.sku, variant.price, variant.stock, variant.attributes); }
    catch (e) { toast.warning(errorText(e)); return; }
    if (product?.variants.some((item) => item.sku === payload.sku)) { toast.warning("SKU đã tồn tại trong sản phẩm này."); return; }
    if (!confirmRemoderationIfNeeded()) return;
    void mutate(
      () => addSellerVariant(product!, payload),
      isApproved
        ? "Đã thêm SKU mới và chuyển sản phẩm sang Chờ duyệt."
        : "Đã lưu SKU và tồn ban đầu trên máy chủ.",
      () => setVariant({ sku: "", price: "", stock: "0", attributes: "{}" }),
    );
  };
  const editVariant = async (variantId: string, payload: UpdateSellerVariant) => {
    if (!product || !confirmRemoderationIfNeeded()) return;
    await mutate(
      () => updateSellerVariant(product, variantId, payload),
      isApproved
        ? "Đã cập nhật SKU và chuyển sản phẩm sang Chờ duyệt."
        : "Đã cập nhật thông tin SKU trên máy chủ.",
    );
  };
  const saveImage = (event: FormEvent) => {
    event.preventDefault();
    if (!confirmRemoderationIfNeeded()) return;
    void mutate(
      () => addSellerImage(product!, imageUrl),
      isApproved
        ? "Đã thêm URL ảnh và chuyển sản phẩm sang Chờ duyệt."
        : "Đã lưu URL ảnh trên máy chủ.",
      () => setImageUrl(""),
    );
  };
  const removeImage = (imageId: string) => {
    if (!product) return;
    if (!window.confirm(isApproved ? "Xóa ảnh này? Sản phẩm sẽ chuyển về Chờ duyệt." : "Xóa ảnh này khỏi sản phẩm?")) return;
    void mutate(
      () => deleteSellerImage(product, imageId),
      isApproved
        ? "Đã xóa ảnh và chuyển sản phẩm sang Chờ duyệt."
        : "Đã xóa ảnh khỏi sản phẩm.",
    );
  };
  const submit = () => {
    if (!product?.variants.some((item) => item.is_active)) { toast.warning("Cần ít nhất một SKU hoạt động trước khi gửi duyệt."); return; }
    if (!window.confirm("Gửi sản phẩm cho quản trị viên kiểm duyệt?")) return;
    void mutate(() => submitSellerProduct(product!), "Máy chủ đã nhận yêu cầu gửi duyệt.");
  };

  return <>
    <PageHeading title={id ? "Chi tiết sản phẩm của gian hàng" : "Tạo sản phẩm mới"} description="Lưu bản nháp trước, sau đó lưu từng SKU và URL ảnh. Không có thao tác lưu giả lập trên trình duyệt." action={<Link to="/seller/products">Danh sách sản phẩm</Link>} />
    {loadError ? <div className="workspace-card" role="alert"><p>{loadError}</p><button className="btn" onClick={() => setReload((value) => value + 1)}>Tải lại</button></div>
      : loading ? <div className="workspace-card" role="status">Đang tải dữ liệu sản phẩm...</div>
      : shops.length === 0 ? <div className="workspace-card"><p>Bạn chưa có gian hàng.</p><Link to="/seller/register">Đăng ký mở gian hàng</Link></div>
      : <>
        {stale && <button className="btn" disabled={busy} onClick={() => setReload((value) => value + 1)}>Tải lại dữ liệu máy chủ</button>}
        {product && <div className="workspace-card"><p>Trạng thái: <b>{statusNames[product.status] || product.status}</b> · ID: {product.id}</p>{product.status === "rejected" && <p role="alert">Lý do từ chối: {product.rejection_reason || "Máy chủ chưa cung cấp lý do."}</p>}{product.status === "approved" && <p>Sản phẩm đang hiển thị (Đã duyệt). Nếu chỉnh sửa tên, mô tả, giá/thuộc tính SKU hoặc ảnh, sản phẩm sẽ tự chuyển sang <b>Chờ duyệt</b> để Admin kiểm duyệt lại. Riêng điều chỉnh tồn kho được áp dụng trực tiếp.</p>}{!editable && <p>Tên, mô tả, SKU và ảnh tạm khóa trong khi sản phẩm đang chờ quản trị viên duyệt. Bạn vẫn có thể điều chỉnh tồn kho bên dưới.</p>}</div>}
        <form className="workspace-card workspace-form" onSubmit={(event) => void saveMetadata(event)}>
          <fieldset disabled={disabled || !editable} style={{ border: 0, padding: 0, margin: 0, minWidth: 0 }}>
            <Field label="Gian hàng"><select required value={form.shop_id} disabled={!!id} onChange={(e) => setForm({ ...form, shop_id: e.target.value })}><option value="">Chọn gian hàng đang hoạt động</option>{shops.map((shop) => <option key={shop.id} value={shop.id} disabled={shop.status !== "active"}>{shop.name} ({shop.status})</option>)}</select></Field>
            <Field label="Tên sản phẩm"><input required minLength={3} maxLength={255} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
            <Field label="Slug (duy nhất trong shop)"><input required maxLength={300} pattern="[a-z0-9]+(-[a-z0-9]+)*" disabled={!!id} placeholder="vi-du-san-pham" value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })} /></Field>
            <div className="form-two">
              <Field label="Danh mục"><select required value={form.category_id} disabled={!!id} onChange={(e) => setForm({ ...form, category_id: e.target.value })}><option value="">Chọn danh mục</option>{categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}{id && !categories.some((category) => category.id === form.category_id) && <option value={form.category_id}>Danh mục không còn hoạt động ({form.category_id})</option>}</select></Field>
              <Field label="Thương hiệu"><select value={form.brand_id} disabled={!!id} onChange={(e) => setForm({ ...form, brand_id: e.target.value })}><option value="">Không có thương hiệu</option>{brands.map((brand) => <option key={brand.id} value={brand.id}>{brand.name}</option>)}</select></Field>
            </div>
            <Field label="Mô tả"><textarea rows={5} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
            <p>{id ? (isApproved ? "Lưu thay đổi tên hoặc mô tả sẽ đưa sản phẩm về trạng thái Chờ duyệt để Admin duyệt lại." : "Có thể chỉnh sửa tên và mô tả khi sản phẩm ở trạng thái bản nháp, bị từ chối hoặc đã duyệt.") : "Sau khi tạo bản nháp, tiếp tục thêm SKU và ảnh tại URL có ID máy chủ. Chưa có SKU thì chưa gửi duyệt được."}</p>
            <button className="btn btn-dark" type="submit">{busy ? "Đang lưu..." : id ? (isApproved ? "Lưu & gửi duyệt lại" : "Lưu tên và mô tả") : "Tạo bản nháp trên máy chủ"}</button>
          </fieldset>
        </form>
        {product && <>
          <section className="workspace-card"><h3>SKU, giá và tồn kho</h3><p>Có thể cập nhật giá/thuộc tính SKU, thêm SKU mới và điều chỉnh tồn kho. Với sản phẩm đã duyệt, thay đổi giá/thuộc tính/thêm SKU sẽ chuyển sang Chờ duyệt lại.</p>
            {product.variants.length === 0 ? <p>Chưa có SKU.</p> : product.variants.map((item) => <SellerVariantRow key={item.id} variant={item} disabled={disabled} editable={editable} onUpdate={(payload) => editVariant(item.id, payload)} adjust={(delta, reason) => mutate(async () => { await adjustSellerStock(item.id, Number(delta), reason); }, "Máy chủ đã lưu điều chỉnh tồn kho. Không gửi lặp khi mất phản hồi; hãy kiểm tra tồn trước.")} />)}
            {editable && <form className="workspace-form" onSubmit={saveVariant}><fieldset disabled={disabled} style={{ border: 0, padding: 0, minWidth: 0 }}><h4>Thêm SKU mới</h4><div className="form-two"><Field label="Mã SKU"><input required maxLength={100} value={variant.sku} onChange={(e) => setVariant({ ...variant, sku: e.target.value })} /></Field><Field label="Giá (VND, tối đa 2 chữ số thập phân)"><input required inputMode="decimal" value={variant.price} onChange={(e) => setVariant({ ...variant, price: e.target.value })} /></Field></div><Field label="Tồn ban đầu"><input required type="number" min={0} step={1} value={variant.stock} onChange={(e) => setVariant({ ...variant, stock: e.target.value })} /></Field><Field label={'Thuộc tính JSON, ví dụ {"Màu":"Đen","Size":"M"}'}><textarea required rows={2} value={variant.attributes} onChange={(e) => setVariant({ ...variant, attributes: e.target.value })} /></Field><button className="btn" type="submit">Lưu SKU và tồn ban đầu</button></fieldset></form>}
          </section>
          <section className="workspace-card"><h3>Ảnh sản phẩm bằng URL</h3><p>Lưu URL ảnh HTTP/HTTPS công khai. Có thể thêm hoặc xóa ảnh khi sản phẩm không ở trạng thái Chờ duyệt.</p>{product.images.length === 0 ? <p>Chưa có ảnh.</p> : <ul>{product.images.map((image) => <li key={image.id} style={{ display: "flex", gap: 12, alignItems: "center", marginBottom: 6 }}><a href={image.url} target="_blank" rel="noopener noreferrer">Ảnh {image.sort_order + 1}</a>{editable && <button type="button" className="btn" disabled={disabled} onClick={() => removeImage(image.id)}>Xóa ảnh</button>}</li>)}</ul>}{editable && <form className="workspace-form" onSubmit={saveImage}><Field label="URL ảnh"><input type="url" required disabled={disabled} value={imageUrl} onChange={(e) => setImageUrl(e.target.value)} placeholder="https://..." /></Field><button className="btn" disabled={disabled} type="submit">Lưu URL ảnh</button></form>}</section>
          {submittable && <div className="workspace-card"><p>Gửi sản phẩm để quản trị viên xét duyệt. Nếu bị từ chối, bạn có thể sửa và nộp lại.</p><button className="btn btn-dark" disabled={disabled || !product.variants.some((item) => item.is_active)} onClick={submit}>{product.status === "rejected" ? "Nộp lại để duyệt" : "Gửi duyệt"}</button></div>}
        </>}
      </>}
  </>;
}

function SellerVariantRow({
  variant,
  disabled,
  editable,
  onUpdate,
  adjust,
}: {
  variant: SellerVariant;
  disabled: boolean;
  editable: boolean;
  onUpdate: (payload: UpdateSellerVariant) => Promise<void>;
  adjust: (delta: string, reason: string) => Promise<void>;
}) {
  const [delta, setDelta] = useState("");
  const [reason, setReason] = useState("");
  const [uncertain, setUncertain] = useState(false);
  const [editing, setEditing] = useState(false);
  const [editPrice, setEditPrice] = useState(String(variant.price));
  const [editAttributes, setEditAttributes] = useState(JSON.stringify(variant.attributes));
  const [editActive, setEditActive] = useState(variant.is_active);

  useEffect(() => {
    setEditPrice(String(variant.price));
    setEditAttributes(JSON.stringify(variant.attributes));
    setEditActive(variant.is_active);
  }, [variant.price, variant.attributes, variant.is_active]);

  const submitStock = async (event: FormEvent) => {
    event.preventDefault();
    if (!window.confirm(`Điều chỉnh SKU ${variant.sku} thêm ${delta}? Số âm là giảm tồn. Nếu mất phản hồi, kiểm tra số tồn trước khi thao tác lại.`)) return;
    // Clear the delta after every attempt, including lost response, so it cannot be accidentally replayed.
    setUncertain(true);
    await adjust(delta, reason);
    setDelta(""); setReason("");
  };

  const submitEdit = async (event: FormEvent) => {
    event.preventDefault();
    let payload: UpdateSellerVariant;
    try {
      payload = parseVariantUpdateInput(editPrice, editAttributes, editActive);
    } catch (e) {
      toast.warning(errorText(e));
      return;
    }
    await onUpdate(payload);
    setEditing(false);
  };

  return <div style={{ borderTop: "1px solid #aaa", padding: "12px 0" }}>
    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
      <span><b>{variant.sku}</b> · {vnd(Number(variant.price))} · {variant.is_active ? "Hoạt động" : "Ngừng hoạt động"}</span>
      {editable && <button type="button" className="btn" disabled={disabled} onClick={() => setEditing((v) => !v)}>{editing ? "Đóng sửa SKU" : "Sửa giá / thuộc tính"}</button>}
    </div>
    <p>{Object.entries(variant.attributes).map(([key, value]) => `${key}: ${value}`).join(" · ") || "Không có thuộc tính"}</p>
    <p>Tồn: {variant.quantity_on_hand} · Đang giữ: {variant.quantity_reserved} · Khả dụng: {variant.available_quantity}</p>
    {editing && editable && (
      <form className="workspace-form" onSubmit={(event) => void submitEdit(event)} style={{ marginBottom: 12 }}>
        <fieldset disabled={disabled} style={{ border: 0, padding: 0, minWidth: 0 }}>
          <Field label="Giá mới (VND)">
            <input required inputMode="decimal" value={editPrice} onChange={(e) => setEditPrice(e.target.value)} />
          </Field>
          <Field label="Thuộc tính JSON">
            <textarea required rows={2} value={editAttributes} onChange={(e) => setEditAttributes(e.target.value)} />
          </Field>
          <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}>
            <input type="checkbox" checked={editActive} onChange={(e) => setEditActive(e.target.checked)} />
            SKU đang hoạt động
          </label>
          <button className="btn btn-dark" type="submit">Lưu thay đổi SKU</button>
        </fieldset>
      </form>
    )}
    <form className="workspace-form" onSubmit={(event) => void submitStock(event)}><fieldset disabled={disabled} style={{ border: 0, padding: 0, minWidth: 0 }}><div className="form-two"><Field label="Số lượng điều chỉnh (+ / -)"><input type="number" required min={-1_000_000} max={1_000_000} step={1} value={delta} onChange={(e) => { setDelta(e.target.value); setUncertain(false); }} /></Field><Field label="Lý do điều chỉnh"><input required minLength={3} maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></Field></div><button className="btn" type="submit">Điều chỉnh tồn SKU</button></fieldset></form>{uncertain && <p>Đã kết thúc lượt gửi. Kiểm tra thông báo và số tồn máy chủ phía trên; không gửi lại số lượng cũ nếu chưa xác nhận kết quả.</p>}</div>;
}
