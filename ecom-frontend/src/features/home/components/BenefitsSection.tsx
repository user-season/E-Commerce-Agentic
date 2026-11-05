import { Headphones, RotateCcw, ShieldCheck, Truck } from "lucide-react";
const benefits = [
  {
    Icon: Truck,
    title: "Giao hàng toàn quốc",
    text: "Miễn phí tiêu chuẩn từ 499K",
  },
  {
    Icon: RotateCcw,
    title: "Đổi trả dễ dàng",
    text: "Theo chính sách cửa hàng",
  },
  {
    Icon: ShieldCheck,
    title: "An tâm mua sắm",
    text: "Trải nghiệm demo an toàn",
  },
  {
    Icon: Headphones,
    title: "Hỗ trợ tận tâm",
    text: "Sẵn sàng giải đáp thắc mắc",
  },
];
export function BenefitsSection() {
  return (
    <section className="benefits container" aria-label="Lợi ích mua sắm">
      {benefits.map(({ Icon, title, text }) => (
        <div key={title}>
          <Icon size={26} />
          <span>
            <b>{title}</b>
            <small>{text}</small>
          </span>
        </div>
      ))}
    </section>
  );
}
