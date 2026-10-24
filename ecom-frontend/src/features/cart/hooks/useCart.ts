/** Compatibility wrapper for the shared shopping-cart provider. */
import { useShop } from '../../../app/providers/ShopProvider';
export function useCart(){return useShop()}
