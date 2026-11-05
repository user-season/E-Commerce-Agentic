import type { CartLine as ApiCartLine } from '../../../lib/api/services/cartService';
import type { Product } from '../../../data/store';
import type { CartLine } from '../../../app/providers/ShopProvider';

/** Adapt the backend's authoritative cart snapshot to the shared storefront view model. */
export function mapCartLine(line: ApiCartLine): CartLine {
  const optionLabel = Object.entries(line.attributes)
    .map(([name, value]) => `${name}: ${value}`)
    .join(' / ');
  const product: Product = {
    id: line.product_id,
    slug: line.product_slug,
    name: line.product_name,
    category: '',
    brand: line.shop_name,
    image: line.image_url ?? '',
    gallery: line.image_url ? [line.image_url] : [],
    price: line.unit_price,
    rating: 0,
    reviews: 0,
    createdAt: '',
    sellerId: line.shop_id,
    description: '',
    highlights: [],
    specifications: [],
    variants: [{
      id: line.variant_id,
      label: optionLabel || line.sku,
      priceDelta: 0,
      stock: line.available_quantity,
    }],
  };
  const variant = product.variants[0];
  return {
    productId: line.product_id,
    variantId: line.variant_id,
    quantity: line.quantity,
    key: line.id,
    cartItemId: line.id,
    product,
    variant,
    unitPrice: line.unit_price,
    lineTotal: line.subtotal,
  };
}
