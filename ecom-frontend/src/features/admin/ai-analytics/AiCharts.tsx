import { useMemo, useState } from "react";
import { Check, Copy } from "lucide-react";
import type { AiDailyPoint } from "../../../lib/api";
import { toast } from "../../../lib/toast";

export function fmtInt(value: number): string {
  return value.toLocaleString("vi-VN");
}

export function fmtPercent(ratio: number): string {
  return `${(ratio * 100).toFixed(1)}%`;
}

export function fmtDate(value: string): string {
  return new Date(value).toLocaleString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function modeLabel(mode: string): string {
  if (mode === "seller") return "Người bán";
  if (mode === "admin") return "Quản trị";
  return "Khách hàng";
}

function shortDate(isoDate: string): string {
  const parts = isoDate.split("-");
  return parts.length === 3 ? `${parts[2]}/${parts[1]}` : isoDate;
}

export function CopyableTraceId({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);

  async function onCopy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      toast.success("Đã sao chép Trace ID.");
      window.setTimeout(() => setCopied(false), 1400);
    } catch {
      toast.error("Không thể sao chép Trace ID.");
    }
  }

  const label = value.length > 14 ? `${value.slice(0, 8)}…${value.slice(-4)}` : value;
  return (
    <span className="ai-copy-chip" title={value}>
      <span>{label}</span>
      <button type="button" onClick={() => void onCopy()} aria-label={`Sao chép trace ${value}`}>
        {copied ? <Check size={12} /> : <Copy size={12} />}
      </button>
    </span>
  );
}

export function DailyTurnsChart({ series }: { series: AiDailyPoint[] }) {
  const maxVal = useMemo(() => Math.max(1, ...series.map((d) => d.total_turns)), [series]);

  if (series.length === 0) {
    return <p className="muted">Chưa có dữ liệu theo ngày trong khoảng thời gian này.</p>;
  }

  const width = Math.max(540, series.length * 24);
  const height = 210;
  const padLeft = 36;
  const padRight = 14;
  const padTop = 16;
  const padBottom = 34;
  const chartW = width - padLeft - padRight;
  const chartH = height - padTop - padBottom;
  const step = chartW / series.length;
  const barW = Math.max(4, Math.min(26, step * 0.62));
  const labelStride = Math.max(1, Math.ceil(series.length / 10));

  return (
    <div className="ai-chart-wrap">
      <svg
        className="ai-chart-svg"
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="Biểu đồ lượt hỏi AI theo ngày"
      >
        {[0, 0.25, 0.5, 0.75, 1].map((tick) => {
          const y = padTop + chartH * (1 - tick);
          const tickVal = Math.round(maxVal * tick);
          return (
            <g key={tick}>
              <line
                x1={padLeft}
                x2={width - padRight}
                y1={y}
                y2={y}
                stroke="#e2e8f0"
                strokeDasharray={tick === 0 ? undefined : "3 3"}
              />
              <text x={padLeft - 6} y={y + 4} textAnchor="end" fontSize="10" fill="#64748b">
                {tickVal}
              </text>
            </g>
          );
        })}

        {series.map((point, idx) => {
          const x = padLeft + idx * step + (step - barW) / 2;
          const totalH = (point.total_turns / maxVal) * chartH;
          const customerH = (point.customer_turns / maxVal) * chartH;
          const sellerH = (point.seller_turns / maxVal) * chartH;
          const baseY = padTop + chartH;
          const customerY = baseY - customerH;
          const sellerY = customerY - sellerH;
          const showLabel = idx % labelStride === 0 || idx === series.length - 1;

          return (
            <g key={point.date}>
              <title>
                {`${point.date}: ${point.total_turns} lượt (Khách: ${point.customer_turns}, Shop: ${point.seller_turns}, Lỗi: ${point.error_turns}, TB: ${point.avg_latency_ms}ms)`}
              </title>
              {customerH > 0 && (
                <rect x={x} y={customerY} width={barW} height={customerH} rx={3} fill="#1e3a5f" />
              )}
              {sellerH > 0 && (
                <rect x={x} y={sellerY} width={barW} height={sellerH} rx={3} fill="#0f766e" />
              )}
              {point.error_turns > 0 && (
                <circle
                  cx={x + barW / 2}
                  cy={Math.max(padTop + 4, baseY - totalH - 6)}
                  r={3.5}
                  fill="#e11d48"
                />
              )}
              {showLabel && (
                <text x={x + barW / 2} y={height - 10} textAnchor="middle" fontSize="10" fill="#64748b">
                  {shortDate(point.date)}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
