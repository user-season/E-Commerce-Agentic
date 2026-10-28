import { useMemo } from 'react';
import { useSearchParams } from 'react-router';
import { useMarketplace } from '../../../app/providers/MarketplaceProvider';
import type { ProductFilters, ProductSort } from '../types';
import { filterProducts } from '../utils/filterProducts';

export const PAGE_SIZE = 9;
const SORT_OPTIONS: ProductSort[] = ['featured', 'price-asc', 'price-desc', 'rating', 'newest'];
const readNumber = (value: string | null): number | null => {
  if (value === null || value.trim() === '') return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : null;
};

export function useProductListing(wishlistIds: (number | string)[] = []) {
  const [params, setParams] = useSearchParams();
  const {publicProducts:products}=useMarketplace();
  const filters: ProductFilters = useMemo(() => {
    const rawSort = params.get('sort') as ProductSort;
    const categories = params.getAll('category');
    const rawRating = readNumber(params.get('rating')) ?? 0;
    const rawPage = Number(params.get('page') || 1);
    return {
      query: params.get('q') || '',
      categories,brands:params.getAll('brand'),shops:params.getAll('shop'),
      minPrice: readNumber(params.get('min')),
      maxPrice: readNumber(params.get('max')),
      minRating: Math.min(5, Math.max(0, rawRating)),
      inStock: params.get('stock') === '1',
      sort: SORT_OPTIONS.includes(rawSort) ? rawSort : 'featured',
      page: Number.isSafeInteger(rawPage) && rawPage > 0 ? rawPage : 1,
    };
  }, [params]);
  const wishlistOnly = params.get('wishlist') === '1';
  const filtered = useMemo(
    () =>
      filterProducts(products, filters).filter(
        (p) => !wishlistOnly || wishlistIds.some((id) => String(id) === String(p.id)),
      ),
    [products, filters, wishlistOnly, wishlistIds],
  );
  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const page = Math.min(filters.page, totalPages);
  const visibleProducts = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  const update = (key: string, value: string | string[] | null) => {
    setParams(previous => {
      const next = new URLSearchParams(previous);
      next.delete(key);
      if (Array.isArray(value)) value.forEach(item => next.append(key, item));
      else if (value !== null && value !== '') next.set(key, value);
      if (key !== 'page') next.delete('page');
      return next;
    }, { replace: true });
  };
  const clear = () => setParams(new URLSearchParams(), { replace: true });
  return { filters, filtered, visibleProducts, page, totalPages, update, clear };
}
