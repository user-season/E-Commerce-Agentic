import { useEffect, useState } from "react";
import { Link } from "react-router";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { heroSlides } from "../../../data/home";
export function HeroSection() {
  const [slide, setSlide] = useState(0);
  useEffect(() => {
    const t = setInterval(
      () => setSlide((s) => (s + 1) % heroSlides.length),
      7000,
    );
    return () => clearInterval(t);
  }, []);
  const current = heroSlides[slide];
  return (
    <section className="hero-section container">
      <div
        className="hero-main"
        style={{
          backgroundImage: `linear-gradient(90deg,rgba(13,17,21,.9),rgba(13,17,21,.56) 44%,rgba(13,17,21,.1)),url('${current.image}')`,
        }}
      >
        <div className="hero-copy">
          <span className="hero-eyebrow">— {current.eyebrow}</span>
          <h1>{current.title}</h1>
          <p>{current.description}</p>
          <Link
            className="btn btn-white"
            to={`/products?category=${encodeURIComponent(current.category)}`}
          >
            Khám phá ngay <ArrowRight size={18} />
          </Link>
        </div>
        <div className="hero-bottom">
          <span>
            0{slide + 1} / 0{heroSlides.length}
          </span>
          <div className="hero-progress">
            {heroSlides.map((_, i) => (
              <button
                key={i}
                aria-label={`Chọn banner ${i + 1}`}
                className={i === slide ? "current" : ""}
                onClick={() => setSlide(i)}
              />
            ))}
          </div>
          <div className="hero-arrows">
            <button
              aria-label="Banner trước"
              onClick={() =>
                setSlide((slide + heroSlides.length - 1) % heroSlides.length)
              }
            >
              <ArrowLeft size={18} />
            </button>
            <button
              aria-label="Banner sau"
              onClick={() => setSlide((slide + 1) % heroSlides.length)}
            >
              <ArrowRight size={18} />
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
            <p>Tiết kiệm đến 30%</p>
            <Link to="/products?category=Âm thanh">
              Mua ngay <ArrowRight size={16} />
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
            <p>Bộ sưu tập 2026</p>
            <Link to="/products?category=Đồng hồ">
              Khám phá <ArrowRight size={16} />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
