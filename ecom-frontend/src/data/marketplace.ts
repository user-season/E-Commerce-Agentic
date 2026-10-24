/** NAOH offline preview data. No personal data is sent to a server. */
import { demoAddresses } from './checkout';
import { products, sellers, type Product } from './store';
export type Status = 'active'|'suspended';
export type Shop = {id:string;name:string;owner:string;email:string;description:string;status:'pending'|'approved'|'suspended'|'rejected';rating:number;logo:string;banner:string;policy:string;pickup:string};
export type Customer = {id:string;name:string;email:string;phone:string;status:Status;joined:string};
export type Staff = {id:string;name:string;email:string;role:string;enabled:boolean};
export type Review = {id:string;productId:number;author:string;rating:number;comment:string;date:string;mediaName?:string;status:'visible'|'hidden';reply?:string};
export type ReturnTicket = {id:string;orderId:string;productId:number;reason:string;details:string;evidence:string;customerEmail?:string;status:'requested'|'accepted'|'rejected'|'refunded';createdAt:string};
export type Voucher = {id:string;code:string;discount:number;minSpend:number;active:boolean;shopId?:string;expires:string};
export type Message = {id:string;shopId:string;sender:string;text:string;createdAt:string;customerEmail:string};
export type Notice = {id:string;title:string;body:string;read:boolean;createdAt:string};
export type Audit = {id:string;action:string;actor:string;time:string};
export type Address = (typeof demoAddresses)[number];
export type ProductStatus = 'draft'|'pending'|'published'|'rejected'|'hidden'|'archived';
export const seedShops:Shop[]=sellers.map(s=>({id:s.id,name:s.name,owner:s.id==='naoh-official'?'NAOH Commerce':'Tech Hub Team',email:s.id==='naoh-official'?'seller@naoh.shop':'tech@naoh.shop',description:'Cửa hàng công nghệ, phong cách sống và phụ kiện chất lượng.',status:'approved',rating:s.rating,logo:'',banner:'',policy:'Đổi trả trong vòng 14 ngày theo điều kiện sản phẩm.',pickup:'TP. Hồ Chí Minh'}));
seedShops.push({id:'pending-studio',name:'Studio Pending',owner:'Studio ABC',email:'studio@example.test',description:'Hồ sơ gian hàng mẫu chờ duyệt.',status:'pending',rating:0,logo:'',banner:'',policy:'',pickup:'Hà Nội'});
export const seedCustomers:Customer[]=[
{id:'demo',name:'Khách hàng NAOH',email:'demo@naoh.shop',phone:'0900000000',status:'active',joined:'2026-10-01'},
{id:'c2',name:'Nguyễn Minh Anh',email:'minhanh@example.test',phone:'0901234567',status:'active',joined:'2026-10-12'},
{id:'c3',name:'Trần Đức Nam',email:'ducnam@example.test',phone:'0907654321',status:'active',joined:'2026-10-16'}];
export const seedStaff:Staff[]=[{id:'st1',name:'Nhân viên sản phẩm',email:'product@naoh.shop',role:'Quản lý sản phẩm',enabled:true},{id:'st2',name:'Nhân viên đơn hàng',email:'orders@naoh.shop',role:'Xử lý đơn hàng',enabled:true}];
export const seedReviews:Review[]=[{id:'rv1',productId:1,author:'Minh Anh',rating:5,comment:'Sản phẩm đẹp, giao diện mô phỏng rõ ràng.',date:'2026-10-21',status:'visible'},{id:'rv2',productId:2,author:'Hoàng Nam',rating:4,comment:'Thiết kế đơn giản, thích hợp dùng hằng ngày.',date:'2026-10-20',status:'visible'}];
export const seedVouchers:Voucher[]=[{id:'v1',code:'NAOH50',discount:50000,minSpend:500000,active:true,expires:'2026-12-31'},{id:'v2',code:'WELCOME20',discount:20000,minSpend:200000,active:true,expires:'2026-12-31'},{id:'v3',code:'SHOP10',discount:10000,minSpend:150000,active:true,shopId:'naoh-official',expires:'2026-12-31'}];
export const seedNotices:Notice[]=[{id:'n1',title:'Chào mừng đến NAOH!',body:'Khám phá sản phẩm nổi bật và lưu mã ưu đãi dành cho bạn.',read:false,createdAt:'2026-10-24'},{id:'n2',title:'Flash Sale',body:'Ưu đãi giới hạn đang hiển thị trên trang chủ.',read:false,createdAt:'2026-10-23'}];
export const seedMessages:Message[]=[{id:'m1',shopId:'naoh-official',sender:'seller',customerEmail:'demo@naoh.shop',text:'NAOH xin chào! Bạn cần hỗ trợ thông tin gì?',createdAt:'2026-10-23T09:20:00'}];
export const seedSearches=['tai nghe','đồng hồ','laptop'];
export const initialProductStatus: Record<number,ProductStatus> = Object.fromEntries(products.map(p=>[p.id,'published' as ProductStatus]));
export const initialProducts:Product[]=products;
