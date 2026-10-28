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
          <div className="newsletter-icon">
            <Mail size={24} />
          </div>
          <span className="eyebrow">TIN MỚI TỪ NAOH</span>
          <h2>Đón ưu đãi sớm nhất.</h2>
          <p>Đăng ký nhận thông tin sản phẩm mới và các ý tưởng mua sắm.</p>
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
              placeholder="Nhập địa chỉ email"
              aria-label="Địa chỉ email"
            />
            <button>
              Đăng ký <ArrowRight size={16} />
            </button>
          </div>
          {/* <small>
            {done
              ? "Đã ghi nhận trong trình duyệt (demo, chưa gửi email)."
              : "Bản demo chưa kết nối dịch vụ email."}
          </small> */}
        </form>
      </div>
    </section>
  );
}
