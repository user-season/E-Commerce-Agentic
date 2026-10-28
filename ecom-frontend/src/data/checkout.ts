/** Checkout types. Mock addresses and vouchers removed – loaded from DB. */
export type DeliveryAddress = {
  id: string;
  recipient: string;
  phone: string;
  line1: string;
  ward: string;
  city: string;
  isDefault: boolean;
};

// Mặc định rỗng – tải từ DB /users/me/addresses
export const demoAddresses: DeliveryAddress[] = [];

export type ShippingMethod = {
  id: string;
  title: string;
  description: string;
  fee: number;
  freeFrom?: number;
};

export const shippingMethods: ShippingMethod[] = [
  { id: 'standard', title: 'Giao hàng tiêu chuẩn', description: '3–5 ngày làm việc', fee: 30000, freeFrom: 499000 },
  { id: 'express', title: 'Giao hàng nhanh', description: '1–2 ngày làm việc', fee: 60000 },
];

export type PaymentMethod = {
  id: 'cod' | 'bank_transfer' | 'ewallet';
  title: string;
  description: string;
  enabled: boolean;
};

export const paymentMethods: PaymentMethod[] = [
  { id: 'cod', title: 'Thanh toán khi nhận hàng (COD)', description: 'Thanh toán trực tiếp khi nhận hàng', enabled: true },
  { id: 'bank_transfer', title: 'Chuyển khoản ngân hàng', description: 'Chưa kết nối dịch vụ thanh toán', enabled: false },
  { id: 'ewallet', title: 'Ví điện tử', description: 'Chưa kết nối ví điện tử', enabled: false },
];

export const demoVouchers: readonly { code: string; minSubtotal: number; discount: number }[] = [];
