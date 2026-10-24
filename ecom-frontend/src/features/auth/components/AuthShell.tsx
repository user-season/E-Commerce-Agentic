import type { ReactNode } from 'react';
import { Link } from 'react-router';
import { ArrowLeft, ArrowUpRight, BadgeCheck, Gift, ShieldCheck, Sparkles } from 'lucide-react';

type Props = {
  type: 'login' | 'register' | 'forgot';
  eyebrow: string;
  title: string;
  description: string;
  children: ReactNode;
};
export function AuthShell({ type, eyebrow, title, description, children }: Props) {
  return <main className="auth-page">
    <div className="container auth-breadcrumb"><Link to="/"><ArrowLeft size={15}/> Về trang chủ</Link><span>TÀI KHOẢN / {type === 'login' ? 'ĐĂNG NHẬP' : type === 'register' ? 'ĐĂNG KÝ' : 'KHÔI PHỤC'}</span></div>
    <div className="container auth-layout">
      <aside className="auth-story" aria-label="Thông điệp từ NAOH">
        <div className="auth-story-art"/>
        <div className="auth-story-head"><span><Sparkles size={15}/> THE NAOH EXPERIENCE</span><ArrowUpRight size={21}/></div>
        <div className="auth-story-copy"><span className="auth-story-kicker">TẠO NÊN PHONG CÁCH RIÊNG</span><h2>Mọi điều thú vị<br/>bắt đầu <em>từ đây.</em></h2><p>Khám phá thiết kế tinh tế, sản phẩm chọn lọc và những trải nghiệm mua sắm dành riêng cho bạn.</p></div>
        <div className="auth-story-bottom"><div><Gift size={19}/> Ưu đãi thành viên</div><div><ShieldCheck size={19}/> Trải nghiệm an tâm</div></div>
      </aside>
      <section className="auth-form-panel" aria-labelledby="auth-page-heading">
        <div className="auth-form-top"><div className="auth-panel-mark"><BadgeCheck size={21}/></div><span>NAOH MEMBER CLUB</span></div>
        <div className="auth-title-group"><span className="eyebrow">{eyebrow}</span><h1 id="auth-page-heading">{title}</h1><p>{description}</p></div>
        {children}
      </section>
    </div>
    <div className="container auth-page-tail"><span>© 2026 NAOH SHOP</span><span>Thiết kế để mọi trải nghiệm đều đơn giản hơn.</span></div>
  </main>;
}
