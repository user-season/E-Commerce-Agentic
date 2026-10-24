import { ArrowRight, CheckCircle2, LogOut } from 'lucide-react';
import { Link } from 'react-router';
import { useAuth } from '../../../app/providers/AuthProvider';
export function AuthenticatedNotice() {
  const { user, logout } = useAuth();
  if (!user) return null;
  return <div className="auth-success-panel"><CheckCircle2 size={39}/><h2>Bạn đã đăng nhập</h2><p>Xin chào <strong>{user.name}</strong>. Phiên tài khoản demo đang hoạt động trên trình duyệt này.</p><Link className="auth-submit" to="/">Tiếp tục mua sắm <ArrowRight size={18}/></Link><button className="auth-plain-button" onClick={logout} type="button"><LogOut size={16}/> Đăng xuất để dùng tài khoản khác</button></div>;
}
