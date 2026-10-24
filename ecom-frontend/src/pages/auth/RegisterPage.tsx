import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useLocation } from 'react-router';
import { ArrowRight, LockKeyhole, Mail, Phone, UserRound } from 'lucide-react';
import { AuthShell } from '../../features/auth/components/AuthShell';
import { AuthField } from '../../features/auth/components/AuthField';
import { PasswordChecklist } from '../../features/auth/components/PasswordChecklist';
import { GoogleAuthButton } from '../../features/auth/components/GoogleAuthButton';
import { AuthenticatedNotice } from '../../features/auth/components/AuthenticatedNotice';
import { validateRegister } from '../../features/auth/utils/validation';
import type { FieldErrors, RegisterFields } from '../../features/auth/types';
import { useAuth } from '../../app/providers/AuthProvider';
import { useShop } from '../../app/providers/ShopProvider';

const emptyForm: RegisterFields = { name: '', email: '', phone: '', password: '', confirmPassword: '', acceptTerms: false };
export default function RegisterPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated, registerDemo } = useAuth();
  const { notify } = useShop();
  const [fields, setFields] = useState<RegisterFields>(emptyForm);
  const [errors, setErrors] = useState<FieldErrors<RegisterFields>>({});
  const update = (key: keyof Omit<RegisterFields, 'acceptTerms'>, value: string) => {
    setFields(previous => ({ ...previous, [key]: value }));
    setErrors(previous => ({ ...previous, [key]: undefined }));
  };
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const nextErrors = validateRegister(fields);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length) return;
    registerDemo({ name: fields.name, email: fields.email, phone: fields.phone, password: fields.password });
    notify('Tài khoản demo đã được tạo. Bạn đang đăng nhập với hồ sơ này.');
    const rawFrom: unknown = (location.state as { from?: unknown } | null)?.from;
    const redirect = typeof rawFrom === 'string' && rawFrom.startsWith('/') && !rawFrom.startsWith('//') ? rawFrom : '/';
    navigate(redirect, { replace: true });
  };

  return <AuthShell type="register" eyebrow="THAM GIA CỘNG ĐỒNG NAOH" title="Tạo tài khoản mới." description="Tạo hồ sơ để bắt đầu mua sắm, lưu giỏ hàng và khám phá những ưu đãi dành cho thành viên.">
    {isAuthenticated ? <AuthenticatedNotice/> : <>
      <GoogleAuthButton onDemoClick={() => notify('Đăng ký Google cần kết nối OAuth với backend FastAPI.')} />
      <div className="auth-divider"><span>hoặc đăng ký bằng email</span></div>
      <form className="auth-form" onSubmit={onSubmit} noValidate>
        <div className="auth-form-grid">
          <AuthField id="register-name" label="Họ và tên" icon={UserRound} placeholder="Nguyễn Văn A" autoComplete="name" value={fields.name} onChange={value => update('name', value)} error={errors.name} required/>
          <AuthField id="register-phone" label="Số điện thoại" icon={Phone} type="tel" autoComplete="tel" placeholder="09xx xxx xxx" value={fields.phone} onChange={value => update('phone', value)} error={errors.phone}/>
        </div>
        <AuthField id="register-email" label="Địa chỉ email" icon={Mail} type="email" autoComplete="email" placeholder="you@example.com" value={fields.email} onChange={value => update('email', value)} error={errors.email} required/>
        <AuthField id="register-password" label="Mật khẩu" icon={LockKeyhole} type="password" autoComplete="new-password" placeholder="Tạo mật khẩu mạnh" value={fields.password} onChange={value => update('password', value)} error={errors.password} required/>
        {fields.password && <PasswordChecklist password={fields.password}/>}
        <AuthField id="register-confirm" label="Xác nhận mật khẩu" icon={LockKeyhole} type="password" autoComplete="new-password" placeholder="Nhập lại mật khẩu" value={fields.confirmPassword} onChange={value => update('confirmPassword', value)} error={errors.confirmPassword} required/>
        <label className="auth-checkbox auth-terms"><input type="checkbox" checked={fields.acceptTerms} onChange={event => { setFields(previous => ({ ...previous, acceptTerms: event.target.checked })); setErrors(previous => ({ ...previous, acceptTerms: undefined })); }} /> Tôi đồng ý sử dụng trải nghiệm đăng ký demo NAOH (chưa tạo tài khoản thực).</label>
        {errors.acceptTerms && <p className="auth-field-error" role="alert">{errors.acceptTerms}</p>}
        <button className="auth-submit" type="submit">Tạo tài khoản <ArrowRight size={18}/></button>
      </form>
      <p className="auth-switch">Đã có tài khoản? <Link to="/auth/login" state={location.state}>Đăng nhập ngay <ArrowRight size={15}/></Link></p>
      <p className="auth-inline-note">Trong bản demo, bạn được đăng nhập ngay sau khi đăng ký; hệ thống chưa gửi email xác minh hoặc lưu tài khoản lên máy chủ.</p>
    </>}
  </AuthShell>;
}
