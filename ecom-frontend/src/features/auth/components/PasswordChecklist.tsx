import { Check, Circle } from 'lucide-react';
import { passwordRules } from '../utils/validation';
export function PasswordChecklist({ password }: { password: string }) {
  const rules = passwordRules(password);
  const score = rules.filter(rule => rule.valid).length;
  const strength = score === 4 ? 'Mạnh' : score >= 2 ? 'Trung bình' : 'Yếu';
  return <div className="auth-password-guidance" aria-live="polite"><div className="auth-password-bar" aria-label={`Độ mạnh mật khẩu: ${strength}`}>{rules.map((_, i) => <span key={i} className={i < score ? `active strength-${score}` : ''}/>)}</div><div className="auth-password-guidance-top"><strong>Độ mạnh: {strength}</strong><small>{score}/4 yêu cầu</small></div><ul>{rules.map(rule => <li key={rule.label} className={rule.valid ? 'met' : ''}>{rule.valid ? <Check size={13}/> : <Circle size={11}/>} {rule.label}</li>)}</ul></div>;
}
