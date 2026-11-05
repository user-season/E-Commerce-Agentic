import { Link } from "react-router";
import { Heart, MapPin, Package, Ticket, UserRound } from "lucide-react";
import { useAuth } from "../../app/providers/AuthProvider";
import { useShop } from "../../app/providers/ShopProvider";
import { useMarketplace } from "../../app/providers/MarketplaceProvider";
import {
  PageHeading,
  Metric,
} from "../../features/marketplace/components/WorkspaceLayout";
export default function AccountOverviewPage() {
  const a = useAuth(),
    s = useShop(),
    m = useMarketplace();
  const orders = s
    .getDemoOrders()
    .filter((o) => !o.customerEmail || o.customerEmail === a.user?.email);
  return (
    <>
      <PageHeading
        eyebrow="KHÁCH HÀNG NAOH"
        title={`Chào ${a.user?.name || "bạn"}!`}
        description="Trung tâm quản lý mua sắm và các thông tin cá nhân."
      />
      <div className="workspace-metrics">
        <Metric label="Đơn hàng demo" value={orders.length} />
        <Metric label="Sản phẩm yêu thích" value={s.wishlist.length} />
        <Metric label="Địa chỉ giao hàng" value={m.addresses.length} />
        <Metric label="Voucher đã lưu" value={m.savedVouchers.length} />
      </div>
      <div className="quick-links">
        {[
          [UserRound, "Cập nhật hồ sơ", "/account/profile"],
          [Package, "Theo dõi đơn hàng", "/account/orders"],
          [Heart, "Danh sách yêu thích", "/account/wishlist"],
          [MapPin, "Địa chỉ nhận hàng", "/account/addresses"],
          [Ticket, "Voucher của bạn", "/account/vouchers"],
        ].map(([Icon, label, to]) => {
          const I = Icon as typeof Heart;
          return (
            <Link to={String(to)} key={String(to)}>
              <I size={19} />
              {String(label)}
              <span>→</span>
            </Link>
          );
        })}
      </div>
      {/* <div className="workspace-note">
        Đây là phiên bản giao diện. Thông tin thay đổi được lưu trong trình
        duyệt, không đồng bộ lên máy chủ.
      </div> */}
    </>
  );
}
