import { useState } from 'react';
import { ChevronLeft, ChevronRight, Image as ImageIcon } from 'lucide-react';

type Props = { images: string[]; alt: string; video?:string };
export function ProductGallery({ images, alt, video }: Props) {
  const [selected, setSelected] = useState(0);
  const next = (direction: number) => setSelected(current => (current + direction + images.length) % images.length);
  if (!images.length) return <div className="detail-image-empty"><ImageIcon /> Không có hình ảnh</div>;
  return <div className="detail-gallery">
    <div className="detail-gallery-main">
      <img src={images[selected]} alt={`${alt} - ảnh ${selected + 1}`} />
      {images.length > 1 && <div className="detail-gallery-arrows"><button aria-label="Ảnh trước" onClick={() => next(-1)}><ChevronLeft /></button><button aria-label="Ảnh tiếp" onClick={() => next(1)}><ChevronRight /></button></div>}
    </div>
    {video && <div className="product-demo-video"><h3>Video sản phẩm</h3><video controls preload="metadata" src={video}>Trình duyệt không hỗ trợ video.</video></div>}
    {images.length > 1 && <div className="detail-thumbnails">{images.map((image, index) => <button aria-label={`Xem ảnh ${index + 1}`} aria-pressed={selected === index} className={selected === index ? 'selected' : ''} key={`${image}-${index}`} onClick={() => setSelected(index)}><img src={image} alt="" /></button>)}</div>}
  </div>;
}
