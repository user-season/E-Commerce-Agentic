import { useEffect, useState } from "react";

interface UseRedirectCountdownOptions {
  /** Số giây đếm ngược ban đầu (mặc định 4 giây) */
  seconds?: number;
  /** Callback được gọi khi hết thời gian đếm ngược */
  onComplete: () => void;
  /** Cho phép tạm dừng nếu cần */
  paused?: boolean;
}

/**
 * useRedirectCountdown – Hook quản lý đếm ngược thời gian và tự động chuyển hướng.
 * Đảm bảo tự dọn dẹp (clearTimeout) khi component unmount,
 * tránh rò rỉ bộ nhớ hoặc trigger state update sau khi unmount.
 */
export function useRedirectCountdown({
  seconds = 4,
  onComplete,
  paused = false,
}: UseRedirectCountdownOptions) {
  const [secondsLeft, setSecondsLeft] = useState(seconds);

  useEffect(() => {
    if (paused) return;

    if (secondsLeft <= 0) {
      onComplete();
      return;
    }

    const timer = window.setTimeout(() => {
      setSecondsLeft((prev) => prev - 1);
    }, 1000);

    return () => {
      window.clearTimeout(timer);
    };
  }, [secondsLeft, paused, onComplete]);

  return {
    secondsLeft,
    reset: () => setSecondsLeft(seconds),
  };
}
