import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import {
  ApiError,
  ordersService,
  usersService,
  type AddressRead,
} from "../../../lib/api";
import type { AddressCreate } from "../../../lib/api/services/usersService";
import type {
  DirectCheckoutQuote,
  DirectCheckoutRequest,
} from "../../../lib/api/services/ordersService";
import { moneyDecimal } from "../../../lib/money";
import { toast } from "../../../lib/toast";

export type DirectCheckoutInput = {
  open: boolean;
  variantId: string;
  quantity: number;
  maxStock: number;
  onSuccess?: () => void;
};

export function useDirectCheckout({
  open,
  variantId,
  quantity,
  maxStock,
  onSuccess,
}: DirectCheckoutInput) {
  const navigate = useNavigate();
  const [addresses, setAddresses] = useState<AddressRead[]>([]);
  const [addressesLoading, setAddressesLoading] = useState(false);
  const [addressId, setAddressId] = useState("");
  const [savingAddress, setSavingAddress] = useState(false);
  const [addressError, setAddressError] = useState("");
  const [quoteState, setQuoteState] = useState<{
    key: string;
    quote: DirectCheckoutQuote | null;
    error: string;
  }>({ key: "", quote: null, error: "" });
  const [quoteLoading, setQuoteLoading] = useState(false);
  const [revision, setRevision] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [pendingPayload, setPendingPayload] = useState<DirectCheckoutRequest | null>(null);
  const pendingRef = useRef<DirectCheckoutRequest | null>(null);
  pendingRef.current = pendingPayload;
  const lock = useRef(false);

  const ready = open && !addressesLoading && Boolean(addressId) && Boolean(variantId) && quantity >= 1;
  const quoteKey = JSON.stringify([addressId, variantId, quantity, revision]);
  const quote = ready && quoteState.key === quoteKey ? quoteState.quote : null;
  const currentQuoteKey = useRef(quoteKey);
  currentQuoteKey.current = quoteKey;

  useEffect(() => {
    if (!open) {
      setError("");
      setAddressError("");
      setPendingPayload(null);
      pendingRef.current = null;
      return;
    }
    let active = true;
    setAddressesLoading(true);
    setAddressError("");
    usersService
      .listAddresses()
      .then((items) => {
        if (!active) return;
        setAddresses(items);
        setAddressId((prev) =>
          prev && items.some((a) => a.id === prev)
            ? prev
            : items.find((a) => a.is_default)?.id ?? items[0]?.id ?? "",
        );
      })
      .catch((cause: unknown) => {
        if (active) {
          const message =
            cause instanceof ApiError
              ? cause.message
              : "Không thể tải danh sách địa chỉ giao hàng.";
          setAddressError(message);
          toast.error(message, { id: "direct-checkout-address-error" });
        }
      })
      .finally(() => {
        if (active) setAddressesLoading(false);
      });
    return () => {
      active = false;
    };
  }, [open]);

  useEffect(() => {
    if (!ready || pendingPayload) return;
    let active = true;
    setQuoteLoading(true);
    ordersService
      .quoteDirectCheckout({
        address_id: addressId,
        payment_method: "COD",
        variant_id: variantId,
        quantity,
      })
      .then((value) => {
        if (active) setQuoteState({ key: quoteKey, quote: value, error: "" });
      })
      .catch((cause: unknown) => {
        if (active) {
          const message =
            cause instanceof ApiError
              ? cause.message
              : "Không thể tải báo giá COD. Vui lòng thử lại.";
          setQuoteState({
            key: quoteKey,
            quote: null,
            error: message,
          });
          toast.error(message, { id: "direct-checkout-quote-error" });
        }
      })
      .finally(() => {
        if (active) setQuoteLoading(false);
      });
    return () => {
      active = false;
    };
  }, [quoteKey, ready, Boolean(pendingPayload)]);

  const createInlineAddress = async (input: AddressCreate): Promise<boolean> => {
    setSavingAddress(true);
    setAddressError("");
    try {
      const created = await usersService.addAddress({
        ...input,
        is_default: addresses.length === 0 ? true : input.is_default,
      });
      setAddresses((prev) => [created, ...prev]);
      setAddressId(created.id);
      toast.success("Đã lưu địa chỉ giao hàng mới.");
      return true;
    } catch (cause: unknown) {
      const message =
        cause instanceof ApiError
          ? cause.message
          : "Không thể lưu địa chỉ giao hàng. Vui lòng thử lại.";
      setAddressError(message);
      toast.error(message);
      return false;
    } finally {
      setSavingAddress(false);
    }
  };

  const placeDirectOrder = async () => {
    if (lock.current) return;
    setError("");
    const retry = pendingRef.current;
    if (!retry) {
      if (!ready || !quote || quoteLoading || currentQuoteKey.current !== quoteKey) {
        const message = "Vui lòng chờ báo giá COD hoàn tất trước khi đặt hàng.";
        setError(message);
        toast.warning(message);
        return;
      }
      if (!addresses.some((item) => item.id === addressId)) {
        const message = "Vui lòng chọn địa chỉ nhận hàng.";
        setError(message);
        toast.warning(message);
        return;
      }
      if (quantity > maxStock) {
        const message = "Số lượng vượt quá tồn kho khả dụng.";
        setError(message);
        toast.warning(message);
        return;
      }
    }

    const payload: DirectCheckoutRequest = retry ?? {
      address_id: addressId,
      payment_method: "COD",
      variant_id: variantId,
      quantity,
      expected_total: moneyDecimal(quote!.total_amount),
      quote_token: quote!.quote_token,
      idempotency_key: crypto.randomUUID(),
    };

    lock.current = true;
    setSubmitting(true);
    pendingRef.current = payload;
    setPendingPayload(payload);

    try {
      const order = await ordersService.directCheckout(payload);
      pendingRef.current = null;
      setPendingPayload(null);
      toast.success("Đặt hàng thành công!");
      onSuccess?.();
      navigate(`/orders/${order.id}/success`, { replace: true });
    } catch (cause: unknown) {
      if (
        cause instanceof ApiError &&
        cause.status >= 400 &&
        cause.status < 500 &&
        cause.status !== 408 &&
        cause.status !== 429
      ) {
        pendingRef.current = null;
        setPendingPayload(null);
        currentQuoteKey.current = "";
        setQuoteState({ key: "", quote: null, error: "" });
        if (cause.status === 409 && cause.message.includes("prices changed")) {
          const message =
            "Giá sản phẩm vừa thay đổi. Vui lòng xem báo giá mới và bấm đặt hàng lần nữa để xác nhận.";
          setError(message);
          toast.warning(message);
        } else {
          setError(cause.message);
          toast.error(cause.message);
        }
        setRevision((value) => value + 1);
      } else {
        const message =
          "Chưa xác nhận được kết quả đặt hàng. Bấm “Kiểm tra lại đơn vừa gửi” để thử lại an toàn, không tạo đơn trùng.";
        setError(message);
        toast.error(message);
      }
    } finally {
      lock.current = false;
      setSubmitting(false);
    }
  };

  return {
    addresses,
    addressesLoading,
    addressId,
    setAddressId,
    savingAddress,
    addressError,
    createInlineAddress,
    quote,
    quoteLoading: (ready && !quote && !quoteState.error) || quoteLoading,
    quoteError: quoteState.key === quoteKey ? quoteState.error : "",
    refreshQuote: () => setRevision((value) => value + 1),
    canSubmit:
      Boolean(pendingPayload) ||
      (Boolean(quote) && !quoteLoading && ready && currentQuoteKey.current === quoteKey),
    recovering: Boolean(pendingPayload),
    submitting,
    error,
    placeDirectOrder,
  };
}
