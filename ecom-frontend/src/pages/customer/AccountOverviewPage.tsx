import { useEffect, useState } from "react";
import { Link } from "react-router";
import {
  Bell,
  Heart,
  MapPin,
  MessageCircle,
  Package,
  Store,
  UserRound,
} from "lucide-react";
import { useAuth } from "../../app/providers/AuthProvider";
import { useShop } from "../../app/providers/ShopProvider";
import { ordersService, usersService } from "../../lib/api";
import {
  PageHeading,
  Metric,
} from "../../features/marketplace/components/WorkspaceLayout";

export default function AccountOverviewPage() {
  const auth = useAuth();
  const shop = useShop();
  const [orderCount, setOrderCount] = useState<number | null>(null);
  const [addressCount, setAddressCount] = useState<number | null>(null);

  useEffect(() => {
    if (!auth.isAuthenticated) return;
    let active = true;
    Promise.allSettled([
      ordersService.listOrders(1, 1),
      usersService.listAddresses(),
    ]).then(([ordersRes, addressesRes]) => {
      if (!active) return;
      if (ordersRes.status === "fulfilled") {
        setOrderCount(ordersRes.value.total);
      }
      if (addressesRes.status === "fulfilled") {
        setAddressCount(addressesRes.value.length);
      }
    });
    return () => {
      active = false;
    };
  }, [auth.isAuthenticated, auth.user?.id]);

  return (
    <>
      <PageHeading
        eyebrow="KHÁCH HÀNG NAOH"
        title={`Chào ${auth.user?.name || "bạn"}!`}
        description="Trung tâm quản lý mua sắm và các thông tin cá nhân."
      />
      <div className="workspace-metrics">
        <Metric label="Đơn hàng đã đặt" value={orderCount ?? "—"} />
        <Metric label="Sản phẩm yêu thích" value={shop.wishlist.length} />
        <Metric label="Cửa hàng đang theo dõi" value={shop.followedShops.length} />
        <Metric label="Địa chỉ giao hàng" value={addressCount ?? "—"} />
      </div>
      <div className="quick-links">
        {[
          [UserRound, "Cập nhật hồ sơ", "/account/profile"],
          [Package, "Theo dõi đơn hàng", "/account/orders"],
          [Heart, "Danh sách yêu thích", "/account/wishlist"],
          [Store, "Cửa hàng đang theo dõi", "/account/followed-shops"],
          [MapPin, "Địa chỉ nhận hàng", "/account/addresses"],
          [Bell, "Thông báo", "/account/notifications"],
          [MessageCircle, "Tin nhắn với cửa hàng", "/account/messages"],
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
    </>
  );
}
