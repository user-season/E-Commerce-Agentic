import { Headphones, RotateCcw, ShieldCheck, Truck } from "lucide-react";

const benefits = [
  {
    Icon: Truck,
    title: "Giao hàng toàn quốc",
    text: "Miễn phí tiêu chuẩn từ 499K",
  },
  {
    Icon: RotateCcw,
    title: "Đổi trả linh hoạt",
    text: "Hỗ trợ nhanh trong 7 ngày",
  },
  {
    Icon: ShieldCheck,
    title: "Mua sắm an tâm",
    text: "Sản phẩm kiểm duyệt & rõ nguồn gốc",
  },
  {
    Icon: Headphones,
    title: "Trợ lý AI 24/7",
    text: "Tư vấn sản phẩm & tra cứu đơn ngay",
  },
];

export function BenefitsSection() {
  return (
    <section className="benefits container" aria-label="Lợi ích mua sắm">
      {benefits.map(({ Icon, title, text }) => (
        <div key={title}>
          <div className="benefit-icon" aria-hidden="true">
            <Icon size={21} />
          </div>
          <span>
            <b>{title}</b>
            <small>{text}</small>
          </span>
        </div>
      ))}
    </section>
  );
}
