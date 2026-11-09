import { Link, useParams } from 'react-router';
import { Pill } from '../../features/marketplace/components/WorkspaceLayout';
import { vnd } from '../../data/store';
import { AdminDetailLayout, DetailFields, detailDate } from '../../features/admin/components/AdminDetailLayout';
import { useAdminDetail } from '../../features/admin/hooks/useAdminDetail';
import { getAdminUser, getAdminShop, getAdminProduct, getAdminApplication } from '../../lib/api/services/adminDetailService';

export function AdminCustomerDetailPage() {
  const { id } = useParams();
  const state = useAdminDetail(id, getAdminUser);
  const user = state.data;
  return <AdminDetailLayout title="Chi tiết người dùng" backTo="/admin/customers" {...state}>
    {user && <>
      <section className="workspace-card"><h3>Thông tin tài khoản</h3><DetailFields fields={[
        ['Họ và tên', user.full_name], ['Email', user.email], ['Số điện thoại', user.phone],
        ['Trạng thái', <Pill status={user.status} />], ['Vai trò', user.roles.join(', ')],
        ['Ngày đăng ký', detailDate(user.created_at)], ['Mã người dùng', user.id],
        ['Số đơn hàng', user.counts.orders], ['Số gian hàng', user.counts.shops],
      ]} /></section>
      <section className="workspace-card"><h3>Địa chỉ đã lưu</h3>
        {!user.addresses.length ? <p>Chưa có địa chỉ đã lưu.</p> : user.addresses.map((address) =>
          <div className="admin-detail-address" key={address.id}><DetailFields fields={[
            ['Người nhận', address.recipient_name], ['Số điện thoại', address.recipient_phone],
            ['Địa chỉ', [address.address_line, address.ward, address.district, address.province].filter(Boolean).join(', ')],
            ['Mặc định', address.is_default ? 'Có' : 'Không'],
          ]} /></div>,
        )}
      </section>
    </>}
  </AdminDetailLayout>;
}

export function AdminShopDetailPage() {
  const { id } = useParams();
  const state = useAdminDetail(id, getAdminShop);
  const shop = state.data;
  return <AdminDetailLayout title="Chi tiết gian hàng" backTo="/admin/sellers" {...state}>
    {shop && <>
      <section className="workspace-card"><h3>{shop.name}</h3><DetailFields fields={[
        ['Mã gian hàng', shop.id], ['Slug', shop.slug], ['Trạng thái', <Pill status={shop.status} />],
        ['Ngày tạo', detailDate(shop.created_at)], ['Số sản phẩm', shop.counts.products], ['Số đơn hàng', shop.counts.orders],
        ['Tạm nghỉ', shop.is_on_vacation ? 'Có' : 'Không'], ['Mô tả', shop.description],
      ]} /></section>
      <section className="workspace-card"><h3>Chủ gian hàng</h3><DetailFields fields={[
        ['Họ và tên', <Link to={`/admin/customers/${shop.owner.id}`}>{shop.owner.full_name}</Link>],
        ['Email', shop.owner.email], ['Số điện thoại', shop.owner.phone], ['Trạng thái tài khoản', <Pill status={shop.owner.status} />],
      ]} /></section>
    </>}
  </AdminDetailLayout>;
}

export function AdminProductDetailPage() {
  const { id } = useParams();
  const state = useAdminDetail(id, getAdminProduct);
  const product = state.data;
  return <AdminDetailLayout title="Chi tiết sản phẩm kiểm duyệt" backTo="/admin/moderation" {...state}>
    {product && <>
      <section className="workspace-card"><h3>{product.name}</h3><DetailFields fields={[
        ['Mã sản phẩm', product.id], ['Slug', product.slug], ['Trạng thái', <Pill status={product.status} />],
        ['Gian hàng', <Link to={`/admin/sellers/${product.shop_id}`}>{product.shop_name}</Link>],
        ['Danh mục', product.category_name], ['Thương hiệu', product.brand_name], ['Ngày tạo', detailDate(product.created_at)],
      ]} /></section>
      <section className="workspace-card"><h3>Mô tả sản phẩm</h3><p className="admin-detail-description">{product.description || 'Chưa có mô tả.'}</p></section>
      <section className="workspace-card"><h3>Hình ảnh sản phẩm</h3>
        {product.images.length ? <div className="admin-detail-images">{product.images.map((image, index) =>
          <img key={image.id} src={image.url} alt={`${product.name} — ảnh ${index + 1}`} loading="lazy" />,
        )}</div> : <p>Chưa có hình ảnh.</p>}
      </section>
      <section className="workspace-card table-scroll"><h3>Biến thể và giá bán</h3>
        {!product.variants.length ? <p>Chưa có biến thể sản phẩm.</p> : <table className="workspace-table">
          <thead><tr><th>SKU</th><th>Thuộc tính</th><th>Giá bán</th><th>Hoạt động</th></tr></thead>
          <tbody>{product.variants.map((variant) => <tr key={variant.id}>
            <td>{variant.sku}</td><td>{Object.entries(variant.attributes).map(([key, value]) => `${key}: ${value}`).join(' · ') || 'Không có'}</td>
            <td>{vnd(Number(variant.price))}</td><td>{variant.is_active ? 'Có' : 'Không'}</td>
          </tr>)}</tbody>
        </table>}
      </section>
    </>}
  </AdminDetailLayout>;
}

export function AdminSellerApplicationDetailPage() {
  const { id } = useParams();
  const state = useAdminDetail(id, getAdminApplication);
  const application = state.data;
  return <AdminDetailLayout title="Chi tiết hồ sơ người bán" backTo="/admin/seller-approvals" {...state}>
    {application && <>
      <section className="workspace-card"><h3>Hồ sơ đăng ký gian hàng</h3><DetailFields fields={[
        ['Mã hồ sơ', application.id], ['Tên gian hàng', application.shop_name], ['Slug', application.slug],
        ['Loại hình kinh doanh', application.business_type === 'company' ? 'Doanh nghiệp' : 'Cá nhân'],
        ['Trạng thái', <Pill status={application.status} />], ['Ngày đăng ký', detailDate(application.created_at)],
        ['Ngày xét duyệt', detailDate(application.reviewed_at)], ['Lý do từ chối', application.rejection_reason],
      ]} /></section>
      <section className="workspace-card"><h3>Người đăng ký</h3><DetailFields fields={[
        ['Họ và tên', <Link to={`/admin/customers/${application.applicant.id}`}>{application.applicant.full_name}</Link>],
        ['Email', application.applicant.email], ['Số điện thoại', application.applicant.phone],
        ['Trạng thái tài khoản', <Pill status={application.applicant.status} />],
      ]} /></section>
    </>}
  </AdminDetailLayout>;
}
