import { useState, type FormEvent } from "react";
import { Mail, ArrowRight } from "lucide-react";

export function NewsletterSection() {
  const [email, setEmail] = useState("");
  const [done, setDone] = useState(false);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (email.trim()) setDone(true);
  };

  return (
    <section className="newsletter-section">
      <div className="container newsletter-inner">
        <div>
          <div className="newsletter-icon" aria-hidden="true">
            <Mail size={22} />
          </div>
          <span className="eyebrow">TIN MỚI TỪ NAOH</span>
          <h2>Đón ưu đãi sớm nhất.</h2>
          <p>
            Đăng ký nhận thông tin bộ sưu tập mới, mã giảm giá và gợi ý mua sắm
            phù hợp với sở thích của bạn.
          </p>
        </div>

        <form onSubmit={submit}>
          <div className="subscribe-input">
            <input
              type="email"
              value={email}
              required
              onChange={(e) => {
                setEmail(e.target.value);
                setDone(false);
              }}
              placeholder="Nhập địa chỉ email của bạn..."
              aria-label="Địa chỉ email"
            />
            <button type="submit">
              Đăng ký <ArrowRight size={15} />
            </button>
          </div>
          <small className={done ? "subscribed" : ""}>
            {done
              ? "Đã đăng ký thành công! Cảm ơn bạn đã đồng hành cùng NAOH."
              : "Không gửi thư rác — bạn có thể hủy đăng ký bất cứ lúc nào."}
          </small>
        </form>
      </div>
    </section>
  );
}
