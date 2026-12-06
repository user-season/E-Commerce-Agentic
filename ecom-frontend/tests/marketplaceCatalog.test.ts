import { describe, expect, it, vi } from 'vitest';
import {
  loadInitialListingProducts,
  mapListingSummary,
  mapProductDetail,
  MARKETPLACE_CATALOG_PAGE_SIZE,
} from '../src/app/providers/marketplaceCatalog';
import type { ProductPage, PublicProductDetail, PublicProductRead } from '../src/lib/api/services/catalogService';
import { catalogService } from '../src/lib/api';

function product(id: string, minPrice = 100, selectedPrice = 250): PublicProductRead {
  return {
    id,
    shop_id: 'shop-1',
    shop_name: 'Shop',
    name: `Product ${id}`,
    slug: `product-${id}`,
    category_id: 'category-1',
    min_price: minPrice,
    average_rating: 0,
    review_count: 0,
    sold_count: 0,
    thumbnail_url: null,
    selected_variant: {
      id: `variant-${id}`,
      product_id: id,
      sku: `SKU-${id}`,
      price: selectedPrice,
      attributes: { Color: 'Blue' },
      is_active: true,
      available_quantity: 5,
    },
  };
}

function page(items: PublicProductRead[], pageNumber: number, totalPages: number): ProductPage {
  return {
    items,
    page: pageNumber,
    page_size: MARKETPLACE_CATALOG_PAGE_SIZE,
    total: totalPages * MARKETPLACE_CATALOG_PAGE_SIZE,
    total_pages: totalPages,
  };
}

describe('marketplace catalog loading', () => {
  it('loads only the initial API page even when the catalog has more pages', async () => {
    const listPage = vi.fn(async () => page([product('one')], 1, 3));

    const products = await loadInitialListingProducts(listPage);

    expect(products.map(({ id }) => id)).toEqual(['one']);
    expect(listPage).toHaveBeenCalledExactlyOnceWith({ page: 1, page_size: 100 });
  });

  it('rejects when the initial catalog page fails', async () => {
    const failure = new Error('page 1 failed');
    const listPage = vi.fn().mockRejectedValue(failure);

    await expect(loadInitialListingProducts(listPage)).rejects.toBe(failure);
  });

  it('maps requested product details into a full cart-compatible product', () => {
    const detail: PublicProductDetail = {
      ...product('one', 100, 250),
      description: 'Full description',
      variants: [
        { id: 'variant-one', product_id: 'one', sku: 'SKU-one', price: 250, attributes: { Color: 'Blue' }, is_active: true, available_quantity: 5 },
      ],
      images: [{ id: 'image-one', product_id: 'one', variant_id: null, url: 'https://example.com/image.png', sort_order: 0 }],
    };

    const mapped = mapProductDetail(detail, new Map([['category-1', 'Category']]));

    expect(mapped).toMatchObject({
      id: 'one', name: 'Product one', category: 'Category', description: 'Full description',
      image: 'https://example.com/image.png', variants: [{ id: 'variant-one', priceDelta: 150, stock: 5 }],
    });
    expect(mapped.summaryOnly).toBeUndefined();
  });
});

describe('shop-filtered catalog requests', () => {
  it('passes shop_id through as a bounded listing filter', async () => {
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify(page([], 1, 1)), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    vi.stubGlobal('fetch', fetch);

    await catalogService.listProducts({ shop_id: 'shop-1', page: 1, page_size: 9 });

    expect(String(fetch.mock.calls[0][0])).toContain('shop_id=shop-1');
    expect(String(fetch.mock.calls[0][0])).toContain('page_size=9');
  });
});

describe('marketplace listing summary mapping', () => {
  it('preserves min_price without inventing a purchasable selected variant', () => {
    const mapped = mapListingSummary(product('one', 100, 250), new Map([['category-1', 'Category']]));

    expect(mapped.price).toBe(100);
    expect(mapped.category).toBe('Category');
    expect(mapped.variants).toEqual([]);
    expect(mapped.summaryOnly).toBe(true);
  });
});
