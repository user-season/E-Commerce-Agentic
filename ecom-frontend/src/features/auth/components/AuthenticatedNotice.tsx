import { ArrowRight, CheckCircle2, LogOut, ShieldAlert, Store, User } from 'lucide-react';
import { Link } from 'react-router';
import { useAuth } from '../../../app/providers/AuthProvider';

export function AuthenticatedNotice() {
  const { user, isAdmin, isSeller, logout } = useAuth();
  if (!user) return null;

  return (
    <div className="auth-success-panel">
      <CheckCircle2 size={39} />
      <h2>Bạn đã đăng nhập</h2>
      <p>
        Xin chào <strong>{user.name}</strong>. Phiên đăng nhập với quyền{' '}
        <strong style={{ color: 'var(--brand-primary)' }}>
          {isAdmin ? 'Quản trị viên (ADMIN)' : isSeller ? 'Người bán (SELLER)' : 'Khách hàng (CUSTOMER)'}
        </strong>{' '}
        đang hoạt động trên trình duyệt.
      </p>

      {isAdmin ? (
        <Link className="auth-submit" to="/admin">
          <ShieldAlert size={18} /> Vào trang Quản trị Admin <ArrowRight size={18} />
        </Link>
      ) : isSeller ? (
        <Link className="auth-submit" to="/seller">
          <Store size={18} /> Vào Kênh Người bán (Seller Center) <ArrowRight size={18} />
        </Link>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10, width: '100%' }}>
          <Link className="auth-submit" to="/account">
            <User size={18} /> Quản lý tài khoản cá nhân <ArrowRight size={18} />
          </Link>
          <Link className="auth-submit" to="/" style={{ background: 'transparent', color: 'var(--text-primary)', border: '1px solid var(--border-color)' }}>
            Tiếp tục mua sắm <ArrowRight size={18} />
          </Link>
        </div>
      )}

      <button className="auth-plain-button" onClick={logout} type="button">
        <LogOut size={16} /> Đăng xuất để dùng tài khoản khác
      </button>
    </div>
  );
}
