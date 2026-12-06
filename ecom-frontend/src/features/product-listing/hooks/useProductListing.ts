import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router';
import { useProducts, PAGE_SIZE } from '../../../hooks/useProducts';
import { catalogService } from '../../../lib/api';
import type { CategoryRead } from '../../../lib/api/services/catalogService';
import type { Product } from '../../../data/store';
import type { ProductFilters } from '../types';

function parsePrice(value: string | null): number | null {
  if (value === null || value.trim() === '') return null;
  const price = Number(value);
  return Number.isFinite(price) && price >= 0 ? price : null;
}

function parseNonNegativeInteger(value: string | null): number | null {
  if (value === null || value.trim() === '') return null;
  const parsed = Number(value);
  return Number.isSafeInteger(parsed) && parsed >= 0 ? parsed : null;
}

function mapProductSummary(product: import('../../../lib/api/services/catalogService').PublicProductRead, categoryNames: Map<string, string>): Product {
  const variant = product.selected_variant;
  return {
    id: product.id, slug: product.slug, name: product.name,
    category: categoryNames.get(product.category_id) ?? product.category_id,
    brand: product.shop_name, image: product.thumbnail_url ?? '', gallery: product.thumbnail_url ? [product.thumbnail_url] : [],
    // The card quick-adds this SKU, so its displayed/base price must match that SKU.
    price: variant.price, rating: product.average_rating, reviews: product.review_count, createdAt: product.created_at ?? '',
    sellerId: product.shop_id, description: '', highlights: [], specifications: [],
    variants: [{
      id: variant.id,
      label: Object.entries(variant.attributes).map(([key, value]) => `${key}: ${value}`).join(' / ') || variant.sku,
      priceDelta: 0, stock: variant.available_quantity,
    }],
  };
}

export function useProductListing() {
  const [params, setParams] = useSearchParams();
  const [categories, setCategories] = useState<CategoryRead[]>([]);
  const [categoryError, setCategoryError] = useState<string | null>(null);
  const [categoriesLoaded, setCategoriesLoaded] = useState(false);
  const [categoryRevision, setCategoryRevision] = useState(0);
  useEffect(() => {
    let active = true;
    setCategoriesLoaded(false);
    setCategoryError(null);
    catalogService.listCategories()
      .then((items) => { if (active) { setCategories(items); setCategoryError(null); setCategoriesLoaded(true); } })
      .catch(() => { if (active) { setCategoryError('Không thể tải danh mục sản phẩm.'); setCategoriesLoaded(true); } });
    return () => { active = false; };
  }, [categoryRevision]);
  const query = params.get('q') || '';
  const categoryIdParam = params.get('category_id');
  const categoryNameParam = params.get('category');
  const categoryParam = categoryIdParam || categoryNameParam;
  const resolvedCategory = categoryParam
    ? categories.find((category) => category.id === categoryParam || category.slug === categoryParam || category.name === categoryParam)
    : undefined;
  // `category_id` is a UUID query parameter in the API. Resolve legacy/name-based
  // URL filters through the category list; never pass an unresolved label as an ID.
  const categoryId = categoryIdParam
    ? resolvedCategory?.id ?? (isUuid(categoryIdParam) ? categoryIdParam : undefined)
    : resolvedCategory?.id;
  const unresolvedCategory = Boolean(categoryParam && !resolvedCategory && !categoryId);
  const categoryLoading = Boolean(categoryParam && !categoriesLoaded);
  const shouldWaitForCategory = categoryLoading;
  const categoryFilterError = unresolvedCategory && categoriesLoaded && !categoryError
    ? 'Không tìm thấy danh mục tương ứng. Vui lòng chọn lại danh mục.'
    : categoryError;
  const categoryIsValid = !categoryParam || Boolean(categoryId);
  const apiCategoryId = categoryIsValid ? categoryId : undefined;

  function isUuid(value: string): boolean {
    return /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);
  }

  const requestedPage = Number.isSafeInteger(Number(params.get('page') || 1)) && Number(params.get('page') || 1) > 0
    ? Number(params.get('page') || 1)
    : 1;
  const sortParam = params.get('sort');
  const sort = sortParam === 'price-asc' ? 'price-asc'
    : sortParam === 'price-desc' ? 'price-desc' : 'newest';
  const apiSort = sort === 'price-asc' ? 'price_asc' : sort === 'price-desc' ? 'price_desc' : 'newest';
  const minPriceParam = params.get('min_price');
  const maxPriceParam = params.get('max_price');
  const minPrice = parsePrice(minPriceParam);
  const maxPrice = parsePrice(maxPriceParam);
  const validPriceRange = minPrice === null || maxPrice === null || minPrice <= maxPrice;
  const minRatingParam = parsePrice(params.get('min_rating'));
  const minRating = minRatingParam !== null && minRatingParam <= 5 ? minRatingParam : 0;
  const minSold = parseNonNegativeInteger(params.get('min_sold'));
  const { products: summaries, page: pageData, loading, error, refetch: refetchProducts } = useProducts({
    search: query || undefined, category_id: shouldWaitForCategory || unresolvedCategory ? undefined : apiCategoryId, page: requestedPage, page_size: PAGE_SIZE, sort: apiSort,
    min_price: validPriceRange ? minPrice ?? undefined : undefined,
    max_price: validPriceRange ? maxPrice ?? undefined : undefined,
    min_rating: minRating || undefined,
    min_sold: minSold ?? undefined,
  });
  const categoryNames = useMemo(() => new Map(categories.map((category) => [category.id, category.name])), [categories]);
  const filtered = useMemo(() => summaries.map((product) => mapProductSummary(product, categoryNames)), [summaries, categoryNames]);
  const filters: ProductFilters = {
    query, categories: categoryParam ? [resolvedCategory?.name ?? categoryParam] : [],
    brands: [], shops: [], minPrice, maxPrice, minRating, minSold, inStock: false,
    sort,
    page: requestedPage,
  };
  const update = (key: string, value: string | string[] | null) => {
    setParams((previous) => {
      const next = new URLSearchParams(previous);
      next.delete(key);
      if (Array.isArray(value)) value.forEach((item) => next.append(key, item));
      else if (value !== null && value !== '') next.set(key, value);
      if (key !== 'page') next.delete('page');
      return next;
    }, { replace: true });
  };
  const updateCategory = (value: string | string[] | null) => {
    setParams((previous) => {
      const next = new URLSearchParams(previous);
      next.delete('category_id');
      next.delete('category');
      if (typeof value === 'string' && value) next.set('category_id', value);
      next.delete('page');
      return next;
    }, { replace: true });
  };
  const updateSalesFloor = (minSold: string | null) => {
    setParams((previous) => {
      const next = new URLSearchParams(previous);
      next.delete('min_sold');
      if (minSold !== null && minSold !== '') next.set('min_sold', minSold);
      next.delete('page');
      return next;
    }, { replace: true });
  };
  const updatePriceRange = (min: string | null, max: string | null) => {
    setParams((previous) => {
      const next = new URLSearchParams(previous);
      next.delete('min_price');
      next.delete('max_price');
      if (min !== null && min !== '') next.set('min_price', min);
      if (max !== null && max !== '') next.set('max_price', max);
      next.delete('page');
      return next;
    }, { replace: true });
  };
  const clear = () => setParams(new URLSearchParams(), { replace: true });
  const refetch = () => {
    setCategoryRevision((revision) => revision + 1);
    refetchProducts();
  };
  return {
    filters, filtered, visibleProducts: filtered,
    page: pageData?.page ?? requestedPage, totalPages: pageData?.total_pages ?? 0, total: pageData?.total ?? 0,
    categories, categoryError: categoryFilterError, selectedShopIds: [], loading: loading || shouldWaitForCategory, error: categoryFilterError ?? error, refetch, update, updateCategory, updatePriceRange, updateSalesFloor, clear,
  };
}
