import { useMemo, useState } from "react";
import type { SellerDailyPointRead } from "../../../lib/api";
import { vnd } from "../../../data/store";

type ChartMode = "revenue" | "orders";

interface SellerRevenueChartProps {
  series: SellerDailyPointRead[];
  days: number;
}

function shortDate(isoDate: string): string {
  const parts = isoDate.split("-");
  return parts.length === 3 ? `${parts[2]}/${parts[1]}` : isoDate;
}

function formatCompactVnd(value: number): string {
  if (value >= 1_000_000_000) {
    const b = value / 1_000_000_000;
    return `${b >= 10 ? b.toFixed(0) : b.toFixed(1).replace(".", ",")}Tỷ`;
  }
  if (value >= 1_000_000) {
    const m = value / 1_000_000;
    return `${m >= 10 ? m.toFixed(0) : m.toFixed(1).replace(".", ",")}Tr`;
  }
  if (value >= 1_000) {
    return `${Math.round(value / 1_000)}K`;
  }
  return String(Math.round(value));
}

export function SellerRevenueChart({ series, days }: SellerRevenueChartProps) {
  const [mode, setMode] = useState<ChartMode>("revenue");
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);

  const parsed = useMemo(
    () =>
      series.map((point) => {
        const delivered = Number(point.revenue_delivered) || 0;
        const inProgress = Number(point.revenue_in_progress) || 0;
        return {
          ...point,
          delivered,
          inProgress,
          totalRevenue: delivered + inProgress,
        };
      }),
    [series],
  );

  const hasAnyActivity = useMemo(
    () => parsed.some((p) => p.total_orders > 0 || p.totalRevenue > 0),
    [parsed],
  );

  const maxVal = useMemo(() => {
    if (mode === "revenue") {
      return Math.max(1, ...parsed.map((p) => p.totalRevenue));
    }
    return Math.max(1, ...parsed.map((p) => p.total_orders));
  }, [parsed, mode]);

  const activePoint = hoveredIdx !== null ? parsed[hoveredIdx] ?? null : null;

  const width = Math.max(560, parsed.length * 22);
  const height = 225;
  const padLeft = 48;
  const padRight = 14;
  const padTop = 18;
  const padBottom = 34;
  const chartW = width - padLeft - padRight;
  const chartH = height - padTop - padBottom;
  const step = parsed.length > 0 ? chartW / parsed.length : chartW;
  const barW = Math.max(5, Math.min(28, step * 0.62));
  const labelStride = Math.max(1, Math.ceil(parsed.length / 10));

  return (
    <section className="sd-panel" aria-label="Biểu đồ xu hướng doanh thu và đơn hàng">
      <div className="sd-panel-head">
        <div>
          <h3>Xu hướng kinh doanh ({days} ngày gần nhất)</h3>
          <p className="sd-panel-sub">
            {activePoint ? (
              <>
                <strong>{shortDate(activePoint.date)}:</strong> Đã giao{" "}
                <b>{vnd(activePoint.delivered)}</b> · Đang xử lý{" "}
                <b>{vnd(activePoint.inProgress)}</b> · {activePoint.total_orders} đơn
                {activePoint.cancelled_orders > 0 ? ` (${activePoint.cancelled_orders} hủy)` : ""}
              </>
            ) : (
              "Di chuột vào từng cột để xem chi tiết doanh thu và đơn hàng theo ngày."
            )}
          </p>
        </div>

        <div className="sd-chart-controls">
          <div className="sd-segmented" role="group" aria-label="Chế độ biểu đồ">
            <button
              type="button"
              className={mode === "revenue" ? "active" : ""}
              onClick={() => setMode("revenue")}
            >
              Doanh thu
            </button>
            <button
              type="button"
              className={mode === "orders" ? "active" : ""}
              onClick={() => setMode("orders")}
            >
              Đơn hàng
            </button>
          </div>
        </div>
      </div>

      <div className="sd-legend">
        {mode === "revenue" ? (
          <>
            <span className="sd-legend-item">
              <span className="sd-dot delivered" /> Doanh thu đã giao
            </span>
            <span className="sd-legend-item">
              <span className="sd-dot progress" /> Doanh thu đang xử lý
            </span>
          </>
        ) : (
          <>
            <span className="sd-legend-item">
              <span className="sd-dot orders" /> Tổng đơn phát sinh
            </span>
            <span className="sd-legend-item">
              <span className="sd-dot cancelled" /> Có đơn bị hủy
            </span>
          </>
        )}
      </div>

      {parsed.length === 0 || !hasAnyActivity ? (
        <div className="sd-empty-inline">
          Chưa có phát sinh đơn hàng trong {days} ngày gần nhất.
        </div>
      ) : (
        <div className="sd-chart-wrap" onMouseLeave={() => setHoveredIdx(null)}>
          <svg
            className="sd-chart-svg"
            viewBox={`0 0 ${width} ${height}`}
            role="img"
            aria-label={
              mode === "revenue"
                ? `Biểu đồ doanh thu theo ngày trong ${days} ngày`
                : `Biểu đồ số đơn hàng theo ngày trong ${days} ngày`
            }
          >
            {[0, 0.25, 0.5, 0.75, 1].map((tick) => {
              const y = padTop + chartH * (1 - tick);
              const tickVal = maxVal * tick;
              return (
                <g key={tick}>
                  <line
                    x1={padLeft}
                    x2={width - padRight}
                    y1={y}
                    y2={y}
                    stroke="#e5e9ec"
                    strokeDasharray={tick === 0 ? undefined : "3 3"}
                  />
                  <text
                    x={padLeft - 8}
                    y={y + 4}
                    textAnchor="end"
                    fontSize="10"
                    fill="#64748b"
                  >
                    {mode === "revenue" ? formatCompactVnd(tickVal) : Math.round(tickVal)}
                  </text>
                </g>
              );
            })}

            {parsed.map((point, idx) => {
              const x = padLeft + idx * step + (step - barW) / 2;
              const baseY = padTop + chartH;
              const showLabel = idx % labelStride === 0 || idx === parsed.length - 1;
              const isHovered = hoveredIdx === idx;

              if (mode === "revenue") {
                const deliveredH = (point.delivered / maxVal) * chartH;
                const progressH = (point.inProgress / maxVal) * chartH;
                const deliveredY = baseY - deliveredH;
                const progressY = deliveredY - progressH;

                return (
                  <g
                    key={point.date}
                    className="sd-chart-col"
                    onMouseEnter={() => setHoveredIdx(idx)}
                  >
                    <title>
                      {`${point.date}: Đã giao ${vnd(point.delivered)} · Đang xử lý ${vnd(point.inProgress)} · ${point.total_orders} đơn`}
                    </title>
                    <rect
                      x={padLeft + idx * step}
                      y={padTop}
                      width={step}
                      height={chartH}
                      fill={isHovered ? "rgba(15, 118, 110, 0.06)" : "transparent"}
                    />
                    {deliveredH > 0 && (
                      <rect
                        x={x}
                        y={deliveredY}
                        width={barW}
                        height={deliveredH}
                        rx={2}
                        fill="#0f766e"
                      />
                    )}
                    {progressH > 0 && (
                      <rect
                        x={x}
                        y={progressY}
                        width={barW}
                        height={progressH}
                        rx={2}
                        fill="#38bdf8"
                      />
                    )}
                    {showLabel && (
                      <text
                        x={x + barW / 2}
                        y={height - 10}
                        textAnchor="middle"
                        fontSize="10"
                        fill="#64748b"
                      >
                        {shortDate(point.date)}
                      </text>
                    )}
                  </g>
                );
              }

              const ordersH = (point.total_orders / maxVal) * chartH;
              const ordersY = baseY - ordersH;
              return (
                <g
                  key={point.date}
                  className="sd-chart-col"
                  onMouseEnter={() => setHoveredIdx(idx)}
                >
                  <title>
                    {`${point.date}: ${point.total_orders} đơn (Đã giao: ${point.delivered_orders}, Hủy: ${point.cancelled_orders})`}
                  </title>
                  <rect
                    x={padLeft + idx * step}
                    y={padTop}
                    width={step}
                    height={chartH}
                    fill={isHovered ? "rgba(37, 54, 55, 0.06)" : "transparent"}
                  />
                  {ordersH > 0 && (
                    <rect
                      x={x}
                      y={ordersY}
                      width={barW}
                      height={ordersH}
                      rx={2}
                      fill="#254c49"
                    />
                  )}
                  {point.cancelled_orders > 0 && (
                    <circle
                      cx={x + barW / 2}
                      cy={Math.max(padTop + 5, ordersY - 7)}
                      r={3.5}
                      fill="#dc2626"
                    />
                  )}
                  {showLabel && (
                    <text
                      x={x + barW / 2}
                      y={height - 10}
                      textAnchor="middle"
                      fontSize="10"
                      fill="#64748b"
                    >
                      {shortDate(point.date)}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
        </div>
      )}
    </section>
  );
}
