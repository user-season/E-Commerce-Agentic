import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { AddressSection } from "../src/features/checkout/components/AddressSection";
import { validateAddressPayload } from "../src/pages/customer/ProfilePages";

describe("address validation and rendering", () => {
  it("accepts valid address payload with empty optional district and ward", () => {
    expect(
      validateAddressPayload({
        recipient_name: "Nguyễn Văn A",
        recipient_phone: "0901234567",
        province: "TP. Hồ Chí Minh",
        district: "",
        ward: "",
        address_line: "123 Lê Lợi",
        is_default: false,
      }),
    ).toBeNull();
  });

  it("rejects fields that violate backend schema lengths", () => {
    const valid = {
      recipient_name: "Nguyễn Văn A",
      recipient_phone: "0901234567",
      province: "TP. Hồ Chí Minh",
      district: "",
      ward: "",
      address_line: "123 Lê Lợi",
    };

    expect(validateAddressPayload({ ...valid, recipient_name: " A " })).toContain("2");
    expect(validateAddressPayload({ ...valid, recipient_phone: "1234567" })).toContain("8");
    expect(validateAddressPayload({ ...valid, province: "   " })).toContain("tỉnh/thành");
    expect(validateAddressPayload({ ...valid, address_line: "12" })).toContain("3");
    expect(validateAddressPayload({ ...valid, district: "x".repeat(101) })).toContain("100");
    expect(validateAddressPayload({ ...valid, ward: "y".repeat(101) })).toContain("100");
  });

  it("omits empty ward and district when rendering checkout addresses", () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <AddressSection
          addresses={[
            {
              id: "addr-1",
              recipient_name: "Nguyễn Văn A",
              recipient_phone: "0901234567",
              province: "TP. Hồ Chí Minh",
              district: "",
              ward: "",
              address_line: "123 Lê Lợi",
              is_default: true,
            },
          ]}
          loading={false}
          selected="addr-1"
          onChange={() => undefined}
        />
      </MemoryRouter>,
    );
    expect(html).toContain("123 Lê Lợi, TP. Hồ Chí Minh");
    expect(html).not.toContain(", ,");
  });
});
