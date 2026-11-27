import { useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, Image as ImageIcon } from 'lucide-react';
import type { ImageRead } from '../../../lib/api/services/catalogService';

type Props = {
  images: string[];
  imageItems?: ImageRead[];
  activeVariantId?: string;
  alt: string;
  video?: string;
};

export function ProductGallery({ images, imageItems, activeVariantId, alt, video }: Props) {
  const [selected, setSelected] = useState(0);

  useEffect(() => {
    if (!activeVariantId || !imageItems?.length) return;
    const matchedIndex = imageItems.findIndex((item) => item.variant_id === activeVariantId);
    if (matchedIndex >= 0 && matchedIndex < images.length) {
      setSelected(matchedIndex);
    }
  }, [activeVariantId, imageItems, images.length]);

  const safeIndex = images.length > 0 ? Math.min(selected, images.length - 1) : 0;
  const next = (direction: number) =>
    setSelected((current) => (current + direction + images.length) % images.length);

  if (!images.length) {
    return (
      <div className="detail-image-empty">
        <ImageIcon size={28} />
        <span>Chưa có hình ảnh sản phẩm</span>
      </div>
    );
  }

  return (
    <div className="detail-gallery">
      <div className="detail-gallery-main">
        <img src={images[safeIndex]} alt={`${alt} - ảnh ${safeIndex + 1}`} />
        {images.length > 1 && (
          <>
            <span className="detail-gallery-counter">
              {safeIndex + 1} / {images.length}
            </span>
            <div className="detail-gallery-arrows">
              <button type="button" aria-label="Ảnh trước" onClick={() => next(-1)}>
                <ChevronLeft size={18} />
              </button>
              <button type="button" aria-label="Ảnh tiếp" onClick={() => next(1)}>
                <ChevronRight size={18} />
              </button>
            </div>
          </>
        )}
      </div>
      {video && (
        <div className="product-demo-video">
          <h3>Video sản phẩm</h3>
          <video controls preload="metadata" src={video}>
            Trình duyệt không hỗ trợ video.
          </video>
        </div>
      )}
      {images.length > 1 && (
        <div className="detail-thumbnails">
          {images.map((image, index) => (
            <button
              type="button"
              aria-label={`Xem ảnh ${index + 1}`}
              aria-pressed={safeIndex === index}
              className={safeIndex === index ? 'selected' : ''}
              key={`${image}-${index}`}
              onClick={() => setSelected(index)}
            >
              <img src={image} alt="" />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
