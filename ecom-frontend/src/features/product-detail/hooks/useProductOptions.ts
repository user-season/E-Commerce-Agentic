import { useState } from "react";
import type { Variant } from "../../../data/store";
export function useProductOptions(variants: Variant[]) {
  const [selectedId, setSelectedId] = useState(
    variants.find((v) => v.stock > 0)?.id ?? "",
  );
  const [quantity, setQuantity] = useState(1);
  const variant = variants.find((v) => v.id === selectedId && v.stock > 0);
  return {
    variant,
    quantity,
    selectVariant: (id: string) => {
      if (variants.some((v) => v.id === id && v.stock > 0)) {
        setSelectedId(id);
        setQuantity(1);
      }
    },
    setQuantity: (qty: number) =>
      setQuantity(
        Math.max(1, Math.min(variant?.stock ?? 1, 99, Math.floor(qty) || 1)),
      ),
  };
}
