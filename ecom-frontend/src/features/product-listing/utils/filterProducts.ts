import type { Product } from '../../../data/store';
import type { ProductFilters } from '../types';

export function filterProducts(products: Product[], filters: ProductFilters): Product[] {
  const search = filters.query.trim().toLocaleLowerCase('vi');
  return products
    .filter(product => !search || `${product.name} ${product.category} ${product.brand}`.toLocaleLowerCase('vi').includes(search))
    .filter(product => filters.categories.length === 0 || filters.categories.includes(product.category))
    .filter(product => filters.brands.length===0 || filters.brands.includes(product.brand))
    .filter(product => filters.shops.length===0 || filters.shops.includes(product.sellerId))
    .filter(product => filters.minPrice === null || product.price >= filters.minPrice!)
    .filter(product => filters.maxPrice === null || product.price <= filters.maxPrice!)
    .filter(product => product.rating >= filters.minRating)
    .filter(product => !filters.inStock || product.variants.some(v => v.stock > 0))
    .sort((a, b) => {
      switch (filters.sort) {
        case 'price-asc': return a.price - b.price;
        case 'price-desc': return b.price - a.price;
        case 'rating': return b.rating - a.rating;
        case 'newest': return b.createdAt.localeCompare(a.createdAt);
        default: return String(a.id).localeCompare(String(b.id));
      }
    });
}
