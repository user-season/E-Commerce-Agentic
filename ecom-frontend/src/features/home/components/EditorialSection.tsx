import { Link } from "react-router";
import { ArrowRight, Sparkles } from "lucide-react";
import { useMarketplace } from "../../../app/providers/MarketplaceProvider";

export function EditorialSection() {
  const { publicProducts, categories, shops } = useMarketplace();

  return (
    <section className="editorial container" id="new-arrivals">
      <div className="editorial-visual">
        <img
          src="https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=1200&q=90"
          alt="Bộ sưu tập công nghệ hiện đại"
          loading="lazy"
        />
        <span className="editorial-badge">
          <Sparkles size={14} aria-hidden="true" /> BỘ SƯU TẬP MỚI
        </span>
      </div>

      <div className="editorial-copy">
        <span className="eyebrow">THIẾT KẾ CHO TƯƠNG LAI</span>
        <h2>
          Mỗi ngày
          <br />
          một trải nghiệm
          <br />
          <em>khác biệt.</em>
        </h2>
        <p>
          Từ những phụ kiện tinh tế đến thiết bị công nghệ đột phá — NAOH kết nối
          bạn với hàng trăm sản phẩm tuyển chọn từ các gian hàng uy tín.
        </p>
        <Link className="btn btn-dark" to="/products?sort=newest">
          Khám phá bộ sưu tập <ArrowRight size={16} />
        </Link>

        <div className="editorial-facts">
          <div>
            <strong>{publicProducts.length > 0 ? `${publicProducts.length}+` : "100+"}</strong>
            <span>Sản phẩm chọn lọc</span>
          </div>
          <div>
            <strong>{categories.length > 0 ? categories.length : "6"}</strong>
            <span>Danh mục nổi bật</span>
          </div>
          {shops.length > 0 && (
            <div>
              <strong>{shops.length}+</strong>
              <span>Gian hàng hoạt động</span>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
