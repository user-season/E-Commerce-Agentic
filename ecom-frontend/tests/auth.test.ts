import { describe, expect, it } from 'vitest';
import { isValidPassword, normalizeEmail, validateLogin, validateRegister } from '../src/features/auth/utils/validation';

describe('NAOH demo account form rules', () => {
  it('normalizes emails', () => expect(normalizeEmail('  TEST@NAOH.SHOP  ')).toBe('test@naoh.shop'));
  it('rejects malformed login email and missing password', () => {
    expect(validateLogin({ email: 'broken-email', password: '' })).toEqual({
      email: 'Vui lòng nhập email hợp lệ.',
      password: 'Vui lòng nhập mật khẩu.',
    });
  });
  it('requires a strong registration password', () => {
    expect(isValidPassword('12345678')).toBe(false);
    expect(isValidPassword('Naoh12345!')).toBe(true);
  });
  it('detects confirmation mismatches', () => {
    const errors = validateRegister({name:'Khách hàng',email:'hello@example.com',phone:'',password:'Naoh12345!',confirmPassword:'Different123!',acceptTerms:true});
    expect(errors.confirmPassword).toBeTruthy();
  });
  it('accepts valid demo registration', () => {
    const errors=validateRegister({name:'Nguyễn Minh',email:'hello@example.com',phone:'0901234567',password:'Naoh12345!',confirmPassword:'Naoh12345!',acceptTerms:true});
    expect(errors).toEqual({});
  });
});
