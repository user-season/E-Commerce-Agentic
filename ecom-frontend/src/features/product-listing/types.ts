export type ProductSort = 'featured' | 'price-asc' | 'price-desc' | 'rating' | 'newest';
export type ProductFilters = {
  query: string;
  categories: string[];
  brands:string[];
  shops:string[];
  minPrice: number | null;
  maxPrice: number | null;
  minRating: number;
  inStock: boolean;
  sort: ProductSort;
  page: number;
};
