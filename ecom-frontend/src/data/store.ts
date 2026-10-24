/** NAOH demo catalog – the single source of product, category, seller, variant, stock and price data. */
export type Variant = { id: string; label: string; priceDelta: number; stock: number };
export type Product = {
  id: number; slug: string; name: string; category: string; brand: string;
  image: string; gallery: string[]; video?:string; price: number; originalPrice?: number;
  rating: number; reviews: number; tag?: string; createdAt: string;
  sellerId: string; description: string; highlights: string[];
  specifications: { label: string; value: string }[];
  variants: Variant[];
};
export type Category = { id: string; name: string; image: string };
export const categories: Category[] = [
  {id:'audio',name:'Âm thanh',image:'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=500&q=85'},
  {id:'watch',name:'Đồng hồ',image:'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=500&q=85'},
  {id:'camera',name:'Máy ảnh',image:'https://images.unsplash.com/photo-1516035069371-29a1b244cc32?w=500&q=85'},
  {id:'phone',name:'Điện thoại',image:'https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?w=500&q=85'},
  {id:'accessory',name:'Phụ kiện',image:'https://images.unsplash.com/photo-1572569511254-d8f925fe2cbb?w=500&q=85'},
  {id:'laptop',name:'Laptop',image:'https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=500&q=85'},
];
export const sellers = [{id:'naoh-official',name:'NAOH Official',rating:4.9,response:'Thường phản hồi trong ngày'},{id:'tech-hub',name:'Tech Hub',rating:4.8,response:'Trong vòng 24 giờ'}];
const variants = (stock=14): Variant[] => [
  {id:'standard',label:'Tiêu chuẩn',priceDelta:0,stock},
  {id:'plus',label:'Phiên bản Plus',priceDelta:350000,stock:Math.max(0,Math.floor(stock/2))},
  {id:'limited',label:'Giới hạn',priceDelta:750000,stock:0},
];
const spec = (category:string,brand:string) => [{label:'Danh mục',value:category},{label:'Thương hiệu',value:brand},{label:'Tình trạng',value:'Mới 100% (mô phỏng)'},{label:'Bảo hành',value:'Theo chính sách gian hàng'}];
const make = (id:number,name:string,category:string,brand:string,image:string,price:number,originalPrice:number|undefined,rating:number,reviews:number,tag:string|undefined,createdAt:string,stock:number,sellerId='naoh-official'):Product => ({
  id,slug:String(id),name,category,brand,image,gallery:[image],price,originalPrice,rating,reviews,tag,createdAt,sellerId,
  description:`${name} mang đến trải nghiệm sử dụng thuận tiện với thiết kế chỉn chu và phong cách hiện đại. Thông tin sản phẩm hiện là dữ liệu mô phỏng của NAOH Shop.`,
  highlights:['Thiết kế hiện đại, dễ sử dụng','Sản phẩm được tuyển chọn','Hỗ trợ đổi trả theo chính sách cửa hàng'],
  specifications:spec(category,brand),variants:variants(stock)
});
export const products: Product[] = [
  make(1,'Tai nghe Sony WH-1000XM5','Âm thanh','Sony','https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=800&q=85',6490000,8490000,4.9,128,'-24%','2026-10-18',12),
  make(2,'Đồng hồ Classic Minimal','Đồng hồ','Classic','https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=800&q=85',2590000,undefined,4.8,86,'Mới','2026-10-21',18),
  make(3,'Máy ảnh Digital Pro','Máy ảnh','PhotoLab','https://images.unsplash.com/photo-1516035069371-29a1b244cc32?w=800&q=85',12990000,14500000,4.9,54,'-10%','2026-10-11',8),
  make(4,'Điện thoại Premium Edition','Điện thoại','Mobile+','https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?w=800&q=85',18990000,undefined,4.7,214,undefined,'2026-10-04',20),
  make(5,'Tai nghe Wireless Studio','Âm thanh','Studio','https://images.unsplash.com/photo-1572569511254-d8f925fe2cbb?w=800&q=85',1290000,1790000,4.8,152,'-28%','2026-10-13',45),
  make(6,'Laptop UltraBook Air','Laptop','Ultrabook','https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=800&q=85',21490000,undefined,4.9,92,'Bán chạy','2026-10-08',9),
  make(7,'Đồng hồ Sport Edition','Đồng hồ','Sport','https://images.unsplash.com/photo-1524805444758-089113d48a6d?w=800&q=85',3290000,3990000,4.7,63,'-18%','2026-10-20',11),
  make(8,'Máy ảnh Film Vintage','Máy ảnh','Analog','https://images.unsplash.com/photo-1452780212940-6f5c0d14d848?w=800&q=85',5190000,undefined,4.8,39,'Mới','2026-10-23',6),
  make(9,'Tai nghe Studio Monitor','Âm thanh','Audio','https://images.unsplash.com/photo-1546435770-a3e426bf472b?w=800&q=85',3190000,3990000,4.8,71,'-20%','2026-10-15',21),
  make(10,'Smart Watch Everyday','Đồng hồ','Time+','https://images.unsplash.com/photo-1508685096489-7aacd43bd3b1?w=800&q=85',4790000,undefined,4.6,102,undefined,'2026-10-14',28),
  make(11,'Laptop Creator Edition','Laptop','Creative','https://images.unsplash.com/photo-1517336714731-489689fd1ca8?w=800&q=85',26990000,29990000,4.9,121,'-10%','2026-10-09',5,'tech-hub'),
  make(12,'Ống kính Prime Lens','Máy ảnh','PhotoLab','https://images.unsplash.com/photo-1516035069371-29a1b244cc32?w=800&q=85',4590000,undefined,4.7,43,'Mới','2026-10-24',0,'tech-hub'),
  make(13,'Chuột không dây Compact','Phụ kiện','Tech Hub','https://images.unsplash.com/photo-1527814050087-3793815479db?w=800&q=85',590000,790000,4.7,38,'-25%','2026-10-22',27,'tech-hub'),
  make(14,'Bàn phím Mechanical Slim','Phụ kiện','Tech Hub','https://images.unsplash.com/photo-1587829741301-dc798b83add3?w=800&q=85',1490000,undefined,4.8,49,'Mới','2026-10-23',16,'tech-hub'),
];
export const productById = (id:number) => products.find(p=>p.id===id);
export const defaultVariant = (p: Product) => p.variants.find(v=>v.stock>0);
export const finalPrice = (p:Product,variantId:string) => p.price+(p.variants.find(v=>v.id===variantId)?.priceDelta ?? 0);
export const vnd = (value:number) => new Intl.NumberFormat('vi-VN',{style:'currency',currency:'VND',maximumFractionDigits:0}).format(value);
