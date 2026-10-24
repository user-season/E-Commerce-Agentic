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
              Không chỉ là mua sắm. NAOH mang đến những lựa chọn giúp cuộc sống
              mỗi ngày thêm tiện nghi và cảm hứng.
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
            <Link to="/products?sort=newest">Hàng mới</Link>
            <Link to="/products?category=Âm thanh">Âm thanh</Link>
            <Link to="/products?category=Đồng hồ">Đồng hồ</Link>
          </div>
          <div>
            <h4>Hỗ trợ mua sắm</h4>
            <Link to="/cart">Giỏ hàng</Link>
            <Link to="/account/orders">Đơn hàng</Link>
            <Link to="/account/returns">Đổi trả</Link>
            <a href="mailto:hello@naoh.example">Liên hệ</a>
            <Link to="/seller">Kênh người bán</Link>
            <Link to="/admin">Quản trị demo</Link>
          </div>
          <div>
            <h4>NAOH Shop</h4>
            <p>Email: hello@naoh.example</p>
            <p>Giao diện – chưa xử lý thanh toán thật.</p>
            <div className="trust-line">
              <ShieldCheck size={17} /> Trải nghiệm mua sắm trực quan
            </div>
          </div>
        </div>
        <div className="footer-bottom">
          <span>© 2026 NAOH Shop</span>
          <span>
            Made with care <Heart size={13} />
          </span>
        </div>
      </div>
    </footer>
  );
}
