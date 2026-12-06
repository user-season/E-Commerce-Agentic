import type { FieldErrors, LoginFields, RegisterFields } from "../types";

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const VN_PHONE_REGEX = /^(?:0[35789]\d{8}|\+84[35789]\d{8})$/;
export const normalizeEmail = (value: string) => value.trim().toLowerCase();
export const isValidEmail = (value: string) =>
  EMAIL_REGEX.test(normalizeEmail(value));
export const passwordRules = (password: string) => [
  { label: "Ít nhất 12 ký tự", valid: password.length >= 12 },
  {
    label: "Có chữ thường và chữ hoa",
    valid: /[a-z]/.test(password) && /[A-Z]/.test(password),
  },
  { label: "Có ít nhất một chữ số", valid: /\d/.test(password) },
  { label: "Có ký tự đặc biệt", valid: /[^A-Za-z0-9]/.test(password) },
];
export const isValidPassword = (password: string) =>
  passwordRules(password).every((rule) => rule.valid);

export function validateLogin(fields: LoginFields): FieldErrors<LoginFields> {
  const errors: FieldErrors<LoginFields> = {};
  if (!isValidEmail(fields.email)) errors.email = "Vui lòng nhập email hợp lệ.";
  if (!fields.password) errors.password = "Vui lòng nhập mật khẩu.";
  return errors;
}

export function validateRegister(
  fields: RegisterFields,
): FieldErrors<RegisterFields> {
  const errors: FieldErrors<RegisterFields> = {};
  if (fields.name.trim().length < 2)
    errors.name = "Tên hiển thị cần ít nhất 2 ký tự.";
  if (!isValidEmail(fields.email)) errors.email = "Vui lòng nhập email hợp lệ.";
  if (
    fields.phone.trim() &&
    !VN_PHONE_REGEX.test(fields.phone.replace(/[ .-]/g, ""))
  )
    errors.phone = "Số điện thoại Việt Nam chưa hợp lệ.";
  if (!isValidPassword(fields.password))
    errors.password =
      "Mật khẩu cần tối thiểu 12 ký tự và đáp ứng đủ các tiêu chí.";
  if (fields.confirm_password !== fields.password)
    errors.confirm_password = "Mật khẩu xác nhận không khớp.";
  if (!fields.acceptTerms)
    errors.acceptTerms = "Vui lòng đồng ý với điều khoản sử dụng của NAOH.";
  return errors;
}
