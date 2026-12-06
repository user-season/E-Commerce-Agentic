import { describe, expect, it } from "vitest";
import {
  formatAttributeKey,
  formatAttributePairs,
  formatDateVi,
  formatVariantLabel,
} from "./formatAttributes";

describe("formatAttributes", () => {
  it("maps known snake_case and English keys to Vietnamese labels", () => {
    expect(formatAttributeKey("mau_sac")).toBe("Màu sắc");
    expect(formatAttributeKey("cau_hinh")).toBe("Cấu hình");
    expect(formatAttributeKey("storage")).toBe("Dung lượng");
    expect(formatAttributeKey("custom_spec")).toBe("Custom spec");
  });

  it("formats variant labels and falls back to SKU when attributes are empty", () => {
    expect(
      formatVariantLabel({ mau_sac: "Đen", cau_hinh: "Tiêu chuẩn" }, "SKU-1"),
    ).toBe("Màu sắc: Đen / Cấu hình: Tiêu chuẩn");
    expect(formatVariantLabel({}, "SKU-ONLY")).toBe("SKU-ONLY");
    expect(formatAttributePairs({ mau_sac: "Đen", empty: "   " })).toEqual([
      { key: "mau_sac", label: "Màu sắc", value: "Đen" },
    ]);
  });

  it("formats ISO dates safely", () => {
    expect(formatDateVi("2026-11-26T00:00:00Z")).toMatch(/26\/11\/2026/);
    expect(formatDateVi(null)).toBe("—");
    expect(formatDateVi("not-a-date")).toBe("—");
  });
});
