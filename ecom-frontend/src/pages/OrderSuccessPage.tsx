import { Link, useParams } from 'react-router';
import { ArrowRight, CheckCircle2, PackageCheck } from 'lucide-react';
import { useShop } from '../app/providers/ShopProvider';
import { vnd } from '../data/store';
export default function OrderSuccessPage(){
  const {orderId}=useParams();const order=useShop().getDemoOrder(orderId??'');
  return <main className="checkout-page container"><div className="checkout-success"><CheckCircle2 size={57}/>{order?<><span className="eyebrow">NAOH · DEMO ORDER</span><h1>Đơn hàng demo đã được ghi nhận!</h1><p>Mã mô phỏng: <strong>{order.id}</strong></p><p>{order.lines.length} SKU · Tổng tiền: <strong>{vnd(order.total)}</strong></p><div className="confirmation-items">{order.lines.map(line=><div key={line.key}><img src={line.product.image} alt={line.product.name}/><span><b>{line.product.name}</b><small>{line.variant.label} × {line.quantity}</small></span><strong>{vnd(line.lineTotal)}</strong></div>)}</div><p>Giỏ hàng đã xóa các SKU vừa đặt. Đây là dữ liệu trình duyệt, chưa tạo đơn trên backend, chưa thanh toán hoặc vận chuyển thực tế.</p><Link to="/products" className="checkout-submit">Tiếp tục mua sắm <ArrowRight size={17}/></Link></>:<><PackageCheck size={46}/><h1>Không tìm thấy đơn demo</h1><p>Đơn có thể nằm trong một trình duyệt khác hoặc dữ liệu đã bị xóa.</p><Link to="/products" className="checkout-submit">Khám phá sản phẩm <ArrowRight size={17}/></Link></>}</div></main>;
}
