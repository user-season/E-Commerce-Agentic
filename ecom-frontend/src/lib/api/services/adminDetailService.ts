import { apiGet } from '../client';
import type { AdminUserRead, AdminShopRead, SellerApplicationRead } from './adminService';
import type { ImageRead, VariantRead } from './catalogService';
import type { AddressRead } from './usersService';

export interface AdminUserSummary extends AdminUserRead {
  phone: string | null;
}

export interface AdminUserDetail extends AdminUserSummary {
  roles: string[];
  created_at: string | null;
  addresses: AddressRead[];
  counts: { orders: number; shops: number };
}

export interface AdminShopDetail extends AdminShopRead {
  description: string | null;
  logo_url: string | null;
  banner_url: string | null;
  is_on_vacation: boolean;
  created_at: string | null;
  owner: AdminUserSummary;
  counts: { products: number; orders: number };
}

export interface AdminProductDetail {
  id: string;
  shop_id: string;
  shop_name: string;
  category_id: string;
  category_name: string;
  brand_id: string | null;
  brand_name: string | null;
  name: string;
  slug: string;
  description: string | null;
  status: string;
  created_at: string | null;
  variants: (Omit<VariantRead, 'available_quantity' | 'price'> & { price: string })[];
  images: ImageRead[];
}

export interface AdminApplicationDetail extends SellerApplicationRead {
  reviewed_by: string | null;
  updated_at: string | null;
  applicant: AdminUserSummary;
}

export const getAdminUser = (id: string) => apiGet<AdminUserDetail>(`/admin/users/${encodeURIComponent(id)}`);
export const getAdminShop = (id: string) => apiGet<AdminShopDetail>(`/admin/shops/${encodeURIComponent(id)}`);
export const getAdminProduct = (id: string) => apiGet<AdminProductDetail>(`/admin/products/${encodeURIComponent(id)}`);
export const getAdminApplication = (id: string) => apiGet<AdminApplicationDetail>(`/admin/seller-applications/${encodeURIComponent(id)}`);
