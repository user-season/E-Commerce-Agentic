import { Link, useParams } from "react-router";
import { vnd } from "../../data/store";
import {
  AdminDetailLayout,
  DetailFields,
  detailDate,
} from "../../features/admin/components/AdminDetailLayout";
import { AdminStatusBadge } from "../../features/admin/components/AdminUi";
import { useAdminDetail } from "../../features/admin/hooks/useAdminDetail";
import {
  getAdminUser,
  getAdminShop,
  getAdminProduct,
  getAdminApplication,
} from "../../lib/api/services/adminDetailService";

export function AdminCustomerDetailPage() {
  const { id } = useParams();
  const state = useAdminDetail(id, getAdminUser);
  const user = state.data;

  return (
    <AdminDetailLayout title="Chi tiết người dùng" backTo="/admin/customers" {...state}>
      {user && (
        <>
          <section className="adm-card">
            <div className="adm-card-head">
              <h3>Thông tin tài khoản</h3>
              <AdminStatusBadge status={user.status} />
            </div>
            <div className="adm-card-pad">
              <DetailFields
                fields={[
                  ["Họ và tên", user.full_name],
                  ["Email", user.email],
                  ["Số điện thoại", user.phone],
                  ["Trạng thái", <AdminStatusBadge status={user.status} />],
                  ["Vai trò", user.roles.join(", ")],
                  ["Ngày đăng ký", detailDate(user.created_at)],
                  ["Mã người dùng", <code className="adm-mono">{user.id}</code>],
                  ["Số đơn hàng", user.counts.orders],
                  ["Số gian hàng", user.counts.shops],
                ]}
              />
            </div>
          </section>

          <section className="adm-card">
            <div className="adm-card-head">
              <h3>Địa chỉ đã lưu ({user.addresses.length})</h3>
            </div>
            <div className="adm-card-pad">
              {!user.addresses.length ? (
                <p className="adm-subtitle" style={{ margin: 0 }}>
                  Chưa có địa chỉ đã lưu.
                </p>
              ) : (
                user.addresses.map((address) => (
                  <div className="admin-detail-address" key={address.id}>
                    <DetailFields
                      fields={[
                        ["Người nhận", address.recipient_name],
                        ["Số điện thoại", address.recipient_phone],
                        [
                          "Địa chỉ",
                          [
                            address.address_line,
                            address.ward,
                            address.district,
                            address.province,
                          ]
                            .filter(Boolean)
                            .join(", "),
                        ],
                        ["Mặc định", address.is_default ? "Có" : "Không"],
                      ]}
                    />
                  </div>
                ))
              )}
            </div>
          </section>
        </>
      )}
    </AdminDetailLayout>
  );
}

export function AdminShopDetailPage() {
  const { id } = useParams();
  const state = useAdminDetail(id, getAdminShop);
  const shop = state.data;

  return (
    <AdminDetailLayout title="Chi tiết gian hàng" backTo="/admin/sellers" {...state}>
      {shop && (
        <>
          <section className="adm-card">
            <div className="adm-card-head">
              <h3>{shop.name}</h3>
              <AdminStatusBadge status={shop.status} />
            </div>
            <div className="adm-card-pad">
              <DetailFields
                fields={[
                  ["Mã gian hàng", <code className="adm-mono">{shop.id}</code>],
                  ["Slug", <code className="adm-mono">{shop.slug}</code>],
                  ["Trạng thái", <AdminStatusBadge status={shop.status} />],
                  ["Ngày tạo", detailDate(shop.created_at)],
                  ["Số sản phẩm", shop.counts.products],
                  ["Số đơn hàng", shop.counts.orders],
                  ["Tạm nghỉ", shop.is_on_vacation ? "Có" : "Không"],
                  ["Mô tả", shop.description],
                ]}
              />
            </div>
          </section>

          <section className="adm-card">
            <div className="adm-card-head">
              <h3>Chủ gian hàng</h3>
            </div>
            <div className="adm-card-pad">
              <DetailFields
                fields={[
                  [
                    "Họ và tên",
                    <Link to={`/admin/customers/${shop.owner.id}`}>
                      {shop.owner.full_name}
                    </Link>,
                  ],
                  ["Email", shop.owner.email],
                  ["Số điện thoại", shop.owner.phone],
                  ["Trạng thái tài khoản", <AdminStatusBadge status={shop.owner.status} />],
                ]}
              />
            </div>
          </section>
        </>
      )}
    </AdminDetailLayout>
  );
}

export function AdminProductDetailPage() {
  const { id } = useParams();
  const state = useAdminDetail(id, getAdminProduct);
  const product = state.data;

  return (
    <AdminDetailLayout
      title="Chi tiết sản phẩm kiểm duyệt"
      backTo="/admin/moderation"
      {...state}
    >
      {product && (
        <>
          <section className="adm-card">
            <div className="adm-card-head">
              <h3>{product.name}</h3>
              <AdminStatusBadge status={product.status} />
            </div>
            <div className="adm-card-pad">
              <DetailFields
                fields={[
                  ["Mã sản phẩm", <code className="adm-mono">{product.id}</code>],
                  ["Slug", <code className="adm-mono">{product.slug}</code>],
                  ["Trạng thái", <AdminStatusBadge status={product.status} />],
                  [
                    "Gian hàng",
                    <Link to={`/admin/sellers/${product.shop_id}`}>
                      {product.shop_name}
                    </Link>,
                  ],
                  ["Danh mục", product.category_name],
                  ["Thương hiệu", product.brand_name],
                  ["Ngày tạo", detailDate(product.created_at)],
                ]}
              />
            </div>
          </section>

          <section className="adm-card">
            <div className="adm-card-head">
              <h3>Mô tả sản phẩm</h3>
            </div>
            <div className="adm-card-pad">
              <p className="admin-detail-description">
                {product.description || "Chưa có mô tả."}
              </p>
            </div>
          </section>

          <section className="adm-card">
            <div className="adm-card-head">
              <h3>Hình ảnh sản phẩm ({product.images.length})</h3>
            </div>
            <div className="adm-card-pad">
              {product.images.length ? (
                <div className="admin-detail-images">
                  {product.images.map((image, index) => (
                    <img
                      key={image.id}
                      src={image.url}
                      alt={`${product.name} — ảnh ${index + 1}`}
                      loading="lazy"
                    />
                  ))}
                </div>
              ) : (
                <p className="adm-subtitle" style={{ margin: 0 }}>
                  Chưa có hình ảnh.
                </p>
              )}
            </div>
          </section>

          <section className="adm-card">
            <div className="adm-card-head">
              <h3>Biến thể và giá bán</h3>
            </div>
            {!product.variants.length ? (
              <div className="adm-card-pad">
                <p className="adm-subtitle" style={{ margin: 0 }}>
                  Chưa có biến thể sản phẩm.
                </p>
              </div>
            ) : (
              <div className="adm-table-wrap">
                <table className="adm-table">
                  <thead>
                    <tr>
                      <th>SKU</th>
                      <th>Thuộc tính</th>
                      <th className="num">Giá bán</th>
                      <th>Hoạt động</th>
                    </tr>
                  </thead>
                  <tbody>
                    {product.variants.map((variant) => (
                      <tr key={variant.id}>
                        <td>
                          <code className="adm-mono">{variant.sku}</code>
                        </td>
                        <td>
                          {Object.entries(variant.attributes)
                            .map(([key, value]) => `${key}: ${value}`)
                            .join(" · ") || "Không có"}
                        </td>
                        <td className="num">
                          <span className="adm-money">{vnd(Number(variant.price))}</span>
                        </td>
                        <td>
                          <AdminStatusBadge
                            status={variant.is_active ? "active" : "draft"}
                          />
                          <span style={{ marginLeft: 6, fontSize: 12, color: "#64748b" }}>
                            {variant.is_active ? "Có" : "Không"}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </AdminDetailLayout>
  );
}

export function AdminSellerApplicationDetailPage() {
  const { id } = useParams();
  const state = useAdminDetail(id, getAdminApplication);
  const application = state.data;

  return (
    <AdminDetailLayout
      title="Chi tiết hồ sơ người bán"
      backTo="/admin/seller-approvals"
      {...state}
    >
      {application && (
        <>
          <section className="adm-card">
            <div className="adm-card-head">
              <h3>Hồ sơ đăng ký gian hàng</h3>
              <AdminStatusBadge status={application.status} />
            </div>
            <div className="adm-card-pad">
              <DetailFields
                fields={[
                  ["Mã hồ sơ", <code className="adm-mono">{application.id}</code>],
                  ["Tên gian hàng", application.shop_name],
                  ["Slug", <code className="adm-mono">{application.slug}</code>],
                  [
                    "Loại hình kinh doanh",
                    application.business_type === "company" ? "Doanh nghiệp" : "Cá nhân",
                  ],
                  ["Trạng thái", <AdminStatusBadge status={application.status} />],
                  ["Ngày đăng ký", detailDate(application.created_at)],
                  ["Ngày xét duyệt", detailDate(application.reviewed_at)],
                  ["Lý do từ chối", application.rejection_reason],
                ]}
              />
            </div>
          </section>

          <section className="adm-card">
            <div className="adm-card-head">
              <h3>Người đăng ký</h3>
            </div>
            <div className="adm-card-pad">
              <DetailFields
                fields={[
                  [
                    "Họ và tên",
                    <Link to={`/admin/customers/${application.applicant.id}`}>
                      {application.applicant.full_name}
                    </Link>,
                  ],
                  ["Email", application.applicant.email],
                  ["Số điện thoại", application.applicant.phone],
                  [
                    "Trạng thái tài khoản",
                    <AdminStatusBadge status={application.applicant.status} />,
                  ],
                ]}
              />
            </div>
          </section>
        </>
      )}
    </AdminDetailLayout>
  );
}
