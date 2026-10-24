/** Checkout choices for UI demo – later replaced by address/shipping/payment APIs. */
export type DeliveryAddress = {id:string; recipient:string;phone:string;line1:string;ward:string;city:string;isDefault:boolean};
export const demoAddresses:DeliveryAddress[] = [
  {id:'home',recipient:'Khách hàng NAOH',phone:'0900 000 000',line1:'12 Đường Mẫu',ward:'Phường Trung Tâm',city:'TP. Hồ Chí Minh',isDefault:true},
  {id:'office',recipient:'Khách hàng NAOH',phone:'0900 000 000',line1:'25 Đường Ví Dụ',ward:'Phường Trung Tâm',city:'TP. Hồ Chí Minh',isDefault:false}
];
export type ShippingMethod = {id:string;title:string;description:string;fee:number;freeFrom?:number};
export const shippingMethods:ShippingMethod[] = [
  {id:'standard',title:'Giao hàng tiêu chuẩn',description:'3–5 ngày làm việc (demo)',fee:30000,freeFrom:499000},
  {id:'express',title:'Giao hàng nhanh',description:'1–2 ngày làm việc (demo)',fee:60000}
];
export type PaymentMethod = {id:'cod'|'bank_transfer'|'ewallet';title:string;description:string;enabled:boolean};
export const paymentMethods:PaymentMethod[] = [
  {id:'cod',title:'Thanh toán khi nhận hàng (COD)',description:'Mô phỏng giao hàng và thu tiền khi nhận hàng',enabled:true},
  {id:'bank_transfer',title:'Chuyển khoản ngân hàng',description:'Chưa kết nối dịch vụ thanh toán',enabled:false},
  {id:'ewallet',title:'Ví điện tử',description:'Chưa kết nối ví điện tử',enabled:false}
];
export const demoVouchers = [{code:'NAOH50',minSubtotal:500000,discount:50000},{code:'WELCOME20',minSubtotal:200000,discount:20000}] as const;
