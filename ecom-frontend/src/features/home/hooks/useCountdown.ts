import { useEffect, useState } from "react";
export function useCountdown() {
  const [seconds, setSeconds] = useState(8 * 3600 + 24 * 60 + 39);
  useEffect(() => {
    const t = window.setInterval(
      () => setSeconds((s) => (s > 0 ? s - 1 : 8 * 3600 + 24 * 60 + 39)),
      1000,
    );
    return () => window.clearInterval(t);
  }, []);
  return [
    Math.floor(seconds / 3600),
    Math.floor((seconds % 3600) / 60),
    seconds % 60,
  ].map((v) => String(v).padStart(2, "0"));
}
