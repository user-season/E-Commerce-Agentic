export type AuthUser = {
  id: string;
  name: string;
  email: string;
  phone?: string;
};

export type RegisterPayload = {
  name: string;
  email: string;
  phone: string;
  password: string;
};

export type LoginFields = { email: string; password: string };
export type RegisterFields = RegisterPayload & {
  confirm_password: string;
  acceptTerms: boolean;
};
export type FieldErrors<T> = Partial<Record<keyof T, string>>;

/**
 * Kiểu state truyền qua Router navigate giữa RegisterPage, LoginPage, RequireAuth
 */
export type AuthLocationState = {
  from?: unknown;
  registeredEmail?: string;
  successMessage?: string;
};
