import { describe, expect, it, vi } from 'vitest';
import {
  loadAllListingProducts,
  mapListingSummary,
  MARKETPLACE_CATALOG_PAGE_SIZE,
} from '../src/app/providers/marketplaceCatalog';
import type { ProductPage, PublicProductRead } from '../src/lib/api/services/catalogService';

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
  it('loads and aggregates all API pages with page size at most 100', async () => {
    const listPage = vi.fn(async ({ page: pageNumber }: { page: number; page_size: number }) => {
      if (pageNumber === 1) return page([product('one')], 1, 3);
      if (pageNumber === 2) return page([product('two')], 2, 3);
      return page([product('three')], 3, 3);
    });

    const products = await loadAllListingProducts(listPage);

    expect(products.map(({ id }) => id)).toEqual(['one', 'two', 'three']);
    expect(listPage).toHaveBeenCalledTimes(3);
    expect(listPage.mock.calls.map(([params]) => params)).toEqual([
      { page: 1, page_size: 100 },
      { page: 2, page_size: 100 },
      { page: 3, page_size: 100 },
    ]);
  });

  it('rejects the whole catalog load when any page fails', async () => {
    const failure = new Error('page 2 failed');
    const listPage = vi.fn(async ({ page: pageNumber }: { page: number; page_size: number }) => {
      if (pageNumber === 1) return page([product('one')], 1, 2);
      throw failure;
    });

    await expect(loadAllListingProducts(listPage)).rejects.toBe(failure);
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
