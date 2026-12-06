/**
 * Users service – địa chỉ, wishlist, followed shops của user hiện tại.
 * Tương ứng backend prefix: /users/me
 */
import { apiDelete, apiGet, apiPatch, apiPost } from "../client";
import type { UserResponse } from "./authService";

// ─── Types khớp với backend schemas ─────────────────────────────────────────

export interface ProfileUpdate {
  full_name: string;
  phone?: string | null;
}

export interface DeleteAccountPayload {
  current_password?: string | null;
  confirmation: string;
}

export interface AddressCreate {
  recipient_name: string;
  recipient_phone: string;
  province: string;
  district?: string;
  ward?: string;
  address_line: string;
  is_default?: boolean;
}

export interface AddressRead extends AddressCreate {
  id: string;
  district: string;
  ward: string;
}

// ─── Service functions ───────────────────────────────────────────────────────

// -- Hồ sơ & xóa tài khoản ---------------------------------------------------

/** Cập nhật họ tên và số điện thoại tài khoản hiện tại. */
export async function updateProfile(payload: ProfileUpdate): Promise<UserResponse> {
  return apiPatch<UserResponse>("/users/me", payload);
}

/** Xóa tài khoản hiện tại trên máy chủ (thu hồi phiên và ẩn danh dữ liệu). */
export async function deleteMyAccount(payload: DeleteAccountPayload): Promise<void> {
  return apiPost<void>("/users/me/delete", payload);
}

// -- Địa chỉ giao hàng -------------------------------------------------------

/** Lấy danh sách địa chỉ. */
export async function listAddresses(): Promise<AddressRead[]> {
  return apiGet<AddressRead[]>("/users/me/addresses");
}

/** Thêm địa chỉ mới. */
export async function addAddress(payload: AddressCreate): Promise<AddressRead> {
  return apiPost<AddressRead>("/users/me/addresses", payload);
}

/** Xóa địa chỉ theo ID. */
export async function deleteAddress(addressId: string): Promise<void> {
  return apiDelete(`/users/me/addresses/${addressId}`);
}

// -- Wishlist ----------------------------------------------------------------

/** Lấy danh sách product ID trong wishlist. */
export async function listWishlist(): Promise<string[]> {
  return apiGet<string[]>("/users/me/wishlists");
}

/** Thêm sản phẩm vào wishlist. */
export async function addWishlist(productId: string): Promise<void> {
  return apiPost(`/users/me/wishlists/${productId}`);
}

/** Xóa sản phẩm khỏi wishlist. */
export async function removeWishlist(productId: string): Promise<void> {
  return apiDelete(`/users/me/wishlists/${productId}`);
}

// -- Followed Shops ----------------------------------------------------------

/** Lấy danh sách shop đang theo dõi. */
export async function listFollowedShops(): Promise<string[]> {
  return apiGet<string[]>("/users/me/followed-shops");
}

/** Theo dõi một shop. */
export async function followShop(shopId: string): Promise<void> {
  return apiPost(`/users/me/followed-shops/${shopId}`);
}

/** Bỏ theo dõi một shop. */
export async function unfollowShop(shopId: string): Promise<void> {
  return apiDelete(`/users/me/followed-shops/${shopId}`);
}
