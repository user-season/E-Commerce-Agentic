import { useState } from 'react';
import { Eye, EyeOff, type LucideIcon } from 'lucide-react';

type Props = {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  icon: LucideIcon;
  type?: 'text' | 'email' | 'password' | 'tel';
  placeholder?: string;
  autoComplete?: string;
  error?: string;
  required?: boolean;
  autoFocus?: boolean;
};

export function AuthField({
  id,
  label,
  value,
  onChange,
  icon: Icon,
  type = 'text',
  placeholder,
  autoComplete,
  error,
  required = false,
  autoFocus = false,
}: Props) {
  const [visible, setVisible] = useState(false);
  const password = type === 'password';
  const inputType = password && visible ? 'text' : type;

  return (
    <div className={`auth-field${error ? ' auth-field-invalid' : ''}`}>
      <label htmlFor={id}>
        {label}
        {!required && <span className="auth-optional"> (không bắt buộc)</span>}
      </label>
      <div className="auth-input-wrap">
        <Icon size={18} aria-hidden="true" />
        <input
          id={id}
          name={id}
          type={inputType}
          value={value}
          onChange={event => onChange(event.target.value)}
          placeholder={placeholder}
          autoComplete={autoComplete}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : undefined}
          required={required}
          autoFocus={autoFocus}
        />
        {password && (
          <button
            type="button"
            className="auth-visibility"
            onClick={() => setVisible(!visible)}
            aria-label={visible ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
          >
            {visible ? <EyeOff size={18} /> : <Eye size={18} />}
          </button>
        )}
      </div>
      {error && (
        <p className="auth-field-error" id={`${id}-error`} role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
