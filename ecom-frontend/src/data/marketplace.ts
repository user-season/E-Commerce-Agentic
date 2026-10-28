/**
 * NAOH Marketplace types and initial empty states.
 * Toàn bộ dữ liệu mock đã được gỡ bỏ; hệ thống lấy dữ liệu trực tiếp từ DB qua backend API.
 */
import { demoAddresses } from './checkout';
import type { Product } from './store';

export type Status = 'active' | 'suspended';
export type Shop = {
  id: string;
  name: string;
  owner: string;
  email: string;
  description: string;
  status: 'pending' | 'approved' | 'suspended' | 'rejected';
  rating: number;
  logo: string;
  banner: string;
  policy: string;
  pickup: string;
};
export type Customer = { id: string; name: string; email: string; phone: string; status: Status; joined: string };
export type Staff = { id: string; name: string; email: string; role: string; enabled: boolean };
export type Review = {
  id: string;
  productId: number;
  author: string;
  rating: number;
  comment: string;
  date: string;
  mediaName?: string;
  status: 'visible' | 'hidden';
  reply?: string;
};
export type ReturnTicket = {
  id: string;
  orderId: string;
  productId: number;
  reason: string;
  details: string;
  evidence: string;
  customerEmail?: string;
  status: 'requested' | 'accepted' | 'rejected' | 'refunded';
  createdAt: string;
};
export type Voucher = {
  id: string;
  code: string;
  discount: number;
  minSpend: number;
  active: boolean;
  shopId?: string;
  expires: string;
};
export type Message = {
  id: string;
  shopId: string;
  sender: string;
  text: string;
  createdAt: string;
  customerEmail: string;
};
export type Notice = { id: string; title: string; body: string; read: boolean; createdAt: string };
export type Audit = { id: string; action: string; actor: string; time: string };
export type Address = (typeof demoAddresses)[number];
export type ProductStatus = 'draft' | 'pending' | 'published' | 'rejected' | 'hidden' | 'archived';

// Tất cả seed data mock đều được đặt rỗng. Nếu DB chưa có dữ liệu thì để trống trang theo yêu cầu.
export const seedShops: Shop[] = [];
export const seedCustomers: Customer[] = [];
export const seedStaff: Staff[] = [];
export const seedReviews: Review[] = [];
export const seedVouchers: Voucher[] = [];
export const seedNotices: Notice[] = [];
export const seedMessages: Message[] = [];
export const seedSearches: string[] = [];
export const initialProductStatus: Record<number, ProductStatus> = {};
export const initialProducts: Product[] = [];
