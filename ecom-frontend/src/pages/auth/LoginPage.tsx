import { useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router';
import { ArrowRight, LockKeyhole, Mail } from 'lucide-react';
import { AuthShell } from '../../features/auth/components/AuthShell';
import { AuthField } from '../../features/auth/components/AuthField';
import { GoogleAuthButton } from '../../features/auth/components/GoogleAuthButton';
import { AuthenticatedNotice } from '../../features/auth/components/AuthenticatedNotice';
import { validateLogin } from '../../features/auth/utils/validation';
import type { FieldErrors, LoginFields } from '../../features/auth/types';
import { DEMO_ACCOUNT } from '../../data/auth';
import { useAuth } from '../../app/providers/AuthProvider';
import { useShop } from '../../app/providers/ShopProvider';

const initial: LoginFields = { email: '', password: '' };
export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated, loginDemo } = useAuth();
  const { notify } = useShop();
  const [fields, setFields] = useState<LoginFields>(initial);
  const [errors, setErrors] = useState<FieldErrors<LoginFields>>({});
  const [formError, setFormError] = useState('');

  const update = (key: keyof LoginFields, value: string) => {
    setFields(previous => ({ ...previous, [key]: value }));
    setErrors(previous => ({ ...previous, [key]: undefined }));
    setFormError('');
  };
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const nextErrors = validateLogin(fields);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length) return;
    if (!loginDemo(fields.email, fields.password)) {
      setFormError('Email hoặc mật khẩu demo không chính xác. Hãy sử dụng tài khoản mẫu bên dưới.');
      return;
    }
    notify('Đăng nhập tài khoản demo thành công!');
    // Restrict redirect to an internal application route.
    const rawFrom: unknown = (location.state as { from?: unknown } | null)?.from;
    const redirect = typeof rawFrom === 'string' && rawFrom.startsWith('/') && !rawFrom.startsWith('//') ? rawFrom : '/';
    navigate(redirect, { replace: true });
  };

  return <AuthShell type="login" eyebrow="RẤT VUI KHI BẠN QUAY LẠI" title="Chào mừng trở lại." description="Đăng nhập để lưu những sản phẩm yêu thích và tiếp tục hành trình mua sắm cùng NAOH.">
    {isAuthenticated ? <AuthenticatedNotice/> : <>
      <GoogleAuthButton onDemoClick={() => notify('Đăng nhập Google cần kết nối OAuth với backend FastAPI.')} />
      <div className="auth-divider"><span>hoặc đăng nhập bằng email</span></div>
      <form className="auth-form" onSubmit={onSubmit} noValidate>
        <AuthField id="login-email" label="Địa chỉ email" icon={Mail} type="email" autoComplete="email" placeholder="you@example.com" value={fields.email} onChange={value => update('email', value)} error={errors.email} required/>
        <AuthField id="login-password" label="Mật khẩu" icon={LockKeyhole} type="password" autoComplete="current-password" placeholder="Nhập mật khẩu" value={fields.password} onChange={value => update('password', value)} error={errors.password} required/>
        <div className="auth-form-row"><span className="auth-form-tip">Phiên đăng nhập demo trong tab</span><Link to="/auth/forgot-password">Quên mật khẩu?</Link></div>
        {formError && <p className="auth-form-error" role="alert">{formError}</p>}
        <button className="auth-submit" type="submit">Đăng nhập <ArrowRight size={18}/></button>
      </form>
      <p className="auth-switch">Chưa có tài khoản? <Link to="/auth/register" state={location.state}>Tạo tài khoản mới <ArrowRight size={15}/></Link></p>
      <div className="auth-demo-credentials"><strong>Thử tài khoản demo</strong><div><span>Email: <code>{DEMO_ACCOUNT.email}</code></span><span>Mật khẩu: <code>{DEMO_ACCOUNT.password}</code></span></div><button type="button" onClick={() => { setFields({ email: DEMO_ACCOUNT.email, password: DEMO_ACCOUNT.password }); setErrors({}); setFormError(''); }}>Điền thông tin mẫu</button></div>
    </>}
  </AuthShell>;
}
