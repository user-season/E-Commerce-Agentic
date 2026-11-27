import { useEffect, useState } from "react";
import { Link } from "react-router";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { heroSlides } from "../../../data/home";

export function HeroSection() {
  const [slide, setSlide] = useState(0);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused) return;
    const t = setInterval(
      () => setSlide((s) => (s + 1) % heroSlides.length),
      6500,
    );
    return () => clearInterval(t);
  }, [paused]);

  const current = heroSlides[slide];

  return (
    <section className="hero-section container" aria-label="Bộ sưu tập nổi bật">
      <div
        className="hero-main"
        onMouseEnter={() => setPaused(true)}
        onMouseLeave={() => setPaused(false)}
        style={{
          backgroundImage: `linear-gradient(95deg, rgba(16,20,25,.9) 0%, rgba(16,20,25,.58) 48%, rgba(16,20,25,.14) 100%), url('${current.image}')`,
        }}
      >
        <div className="hero-copy">
          <span className="hero-eyebrow">{current.eyebrow}</span>
          <h1>{current.title}</h1>
          <p>{current.description}</p>
          <div className="hero-cta-group">
            <Link
              className="btn btn-white"
              to={`/products?category=${encodeURIComponent(current.category)}`}
            >
              Khám phá ngay <ArrowRight size={17} />
            </Link>
            <Link className="hero-ghost-link" to="/products">
              Tất cả sản phẩm
            </Link>
          </div>
        </div>

        <div className="hero-bottom">
          <span>
            0{slide + 1} / 0{heroSlides.length}
          </span>
          <div className="hero-progress">
            {heroSlides.map((_, i) => (
              <button
                type="button"
                key={i}
                aria-label={`Chọn banner ${i + 1}`}
                aria-current={i === slide ? "true" : undefined}
                className={i === slide ? "current" : ""}
                onClick={() => setSlide(i)}
              />
            ))}
          </div>
          <div className="hero-arrows">
            <button
              type="button"
              aria-label="Banner trước"
              onClick={() =>
                setSlide((slide + heroSlides.length - 1) % heroSlides.length)
              }
            >
              <ArrowLeft size={17} />
            </button>
            <button
              type="button"
              aria-label="Banner sau"
              onClick={() => setSlide((slide + 1) % heroSlides.length)}
            >
              <ArrowRight size={17} />
            </button>
          </div>
        </div>
      </div>

      <div className="hero-side">
        <div className="promo-tile promo-one">
          <div>
            <span>ƯU ĐÃI ĐẶC BIỆT</span>
            <h3>
              Âm thanh
              <br />
              đỉnh cao
            </h3>
            <p>Tiết kiệm đến 30% hôm nay</p>
            <Link to="/products?category=%C3%82m%20thanh">
              Mua ngay <ArrowRight size={15} />
            </Link>
          </div>
        </div>
        <div className="promo-tile promo-two">
          <div>
            <span>PHONG CÁCH MỚI</span>
            <h3>
              Thời gian
              <br />
              là của bạn
            </h3>
            <p>Bộ sưu tập tuyển chọn 2026</p>
            <Link to="/products?category=%C4%90%E1%BB%93ng%20h%E1%BB%93">
              Khám phá <ArrowRight size={15} />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
