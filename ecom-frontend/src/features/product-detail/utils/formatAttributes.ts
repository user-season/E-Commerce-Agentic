const ATTRIBUTE_LABELS: Record<string, string> = {
  mau_sac: "Màu sắc",
  color: "Màu sắc",
  phan_loai: "Phân loại",
  type: "Phân loại",
  cau_hinh: "Cấu hình",
  ket_noi: "Kết nối",
  kich_co: "Kích cỡ",
  size: "Kích cỡ",
  kich_thuoc: "Kích thước",
  dung_tich: "Dung tích",
  dung_luong: "Dung lượng",
  storage: "Dung lượng",
  ram: "RAM",
  quy_cach: "Quy cách",
  ngon_ngu: "Ngôn ngữ",
  chat_lieu: "Chất liệu",
  material: "Chất liệu",
  trong_luong: "Trọng lượng",
  weight: "Trọng lượng",
  xuat_xu: "Xuất xứ",
  origin: "Xuất xứ",
  bao_hanh: "Bảo hành",
  warranty: "Bảo hành",
};

export function formatAttributeKey(key: string): string {
  const normalized = key.trim().toLowerCase();
  if (normalized in ATTRIBUTE_LABELS) {
    return ATTRIBUTE_LABELS[normalized];
  }
  const readable = key.trim().replace(/[_-]+/g, " ");
  return readable ? readable.charAt(0).toUpperCase() + readable.slice(1) : key;
}

export function formatAttributePairs(attributes: Record<string, string> | null | undefined): Array<{ key: string; label: string; value: string }> {
  if (!attributes) return [];
  return Object.entries(attributes)
    .filter(([, value]) => value !== null && value !== undefined && String(value).trim() !== "")
    .map(([key, value]) => ({
      key,
      label: formatAttributeKey(key),
      value: String(value).trim(),
    }));
}

export function formatVariantLabel(
  attributes: Record<string, string> | null | undefined,
  fallbackSku: string,
): string {
  const pairs = formatAttributePairs(attributes);
  if (pairs.length === 0) return fallbackSku;
  return pairs.map((pair) => `${pair.label}: ${pair.value}`).join(" / ");
}

export function formatDateVi(value: string | null | undefined): string {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return "—";
  return parsed.toLocaleDateString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}
