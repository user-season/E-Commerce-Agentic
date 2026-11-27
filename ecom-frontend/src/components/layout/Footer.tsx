import { Heart, Instagram, Mail, ShieldCheck } from "lucide-react";
import { Link } from "react-router";

export function Footer() {
  return (
    <footer className="footer">
      <div className="container">
        <div className="footer-grid">
          <div className="footer-about">
            <Link to="/" className="logo">
              NAOH<span className="logo-dot">.</span>
              <small>SHOP</small>
            </Link>
            <p>
              Không gian mua sắm đa gian hàng kết hợp gợi ý thông minh và trợ lý
              AI, giúp bạn chọn đúng sản phẩm nhanh chóng mỗi ngày.
            </p>
            <div className="social">
              <a
                href="https://www.instagram.com/"
                target="_blank"
                rel="noreferrer"
                aria-label="Instagram"
              >
                <Instagram size={18} />
              </a>
              <a href="mailto:hello@naoh.example" aria-label="Email">
                <Mail size={18} />
              </a>
            </div>
          </div>

          <div>
            <h4>Khám phá</h4>
            <Link to="/products">Tất cả sản phẩm</Link>
            <Link to="/products?sort=newest">Hàng mới về</Link>
            <Link to="/shops">Hệ thống cửa hàng</Link>
            <Link to="/promotions">Voucher &amp; Khuyến mãi</Link>
          </div>

          <div>
            <h4>Hỗ trợ mua sắm</h4>
            <Link to="/cart">Giỏ hàng của tôi</Link>
            <Link to="/account/orders">Theo dõi đơn hàng</Link>
            <Link to="/account/returns">Chính sách đổi trả</Link>
            <Link to="/seller">Kênh người bán</Link>
          </div>

          <div>
            <h4>Liên hệ NAOH</h4>
            <p>Email: hello@naoh.example</p>
            <p>Hỗ trợ khách hàng: 8:00 – 22:00 hằng ngày</p>
            <div className="trust-line">
              <ShieldCheck size={16} /> Mua sắm an tâm · Minh bạch giá
            </div>
          </div>
        </div>

        <div className="footer-bottom">
          <span>© 2026 NAOH Shop. Bảo lưu mọi quyền.</span>
          <span>
            Thiết kế với tâm huyết <Heart size={13} />
          </span>
        </div>
      </div>
    </footer>
  );
}
