import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';

function fmtCompact(n) {
  const value = Number(n || 0);

  if (value >= 1_000_000_000) {
    return `${Number((value / 1_000_000_000).toFixed(2))} tỷ`;
  }

  if (value >= 1_000_000) {
    return `${Math.round(value / 1_000_000)}tr`;
  }

  if (value >= 1_000) {
    return `${Math.round(value / 1_000)}k`;
  }

  return String(value);
}

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload || !payload.length) return null;
  return (
    <div
      style={{
        background: 'var(--bg-panel-raised)',
        border: '1px solid var(--border)',
        borderRadius: 8,
        padding: '10px 14px',
        fontFamily: 'var(--font-mono)',
        fontSize: 12,
      }}
    >
      <div style={{ color: 'var(--text-muted)', marginBottom: 4 }}>{label}</div>
      <div style={{ color: 'var(--accent-gold)' }}>
        {new Intl.NumberFormat('vi-VN').format(payload[0].value)} đ
      </div>
    </div>
  );
}

export default function RevenueTrendChart({ data }) {
  if (!data.length) {
    return (
      <div style={{ height: 280, display: 'flex', alignItems: 'center', color: 'var(--text-muted)', fontSize: 13 }}>
        Chưa có dữ liệu doanh thu từ database.
      </div>
    );
  }

  const maxRevenue = Math.max(...data.map((row) => Number(row.revenue || 0)), 0);
  const yAxisWidth = maxRevenue >= 1_000_000_000 ? 88 : 76;
  const showPoint = data.length === 1;

  return (
    <ResponsiveContainer width="100%" height={280}>
      <AreaChart data={data} margin={{ top: 8, right: 16, left: 8, bottom: 0 }}>
        <defs>
          <linearGradient id="revFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#d4a73d" stopOpacity={0.35} />
            <stop offset="100%" stopColor="#d4a73d" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke="var(--border-soft)" vertical={false} />
        <XAxis
          dataKey="date"
          tick={{ fill: 'var(--text-muted)', fontSize: 11, fontFamily: 'var(--font-mono)' }}
          tickFormatter={(d) => d.slice(5)}
          minTickGap={22}
          interval="preserveStartEnd"
          axisLine={{ stroke: 'var(--border)' }}
          tickLine={false}
        />
        <YAxis
          width={yAxisWidth}
          domain={[0, 'auto']}
          tick={{ fill: 'var(--text-muted)', fontSize: 11, fontFamily: 'var(--font-mono)' }}
          tickFormatter={fmtCompact}
          axisLine={false}
          tickLine={false}
        />
        <Tooltip content={<CustomTooltip />} />
        <Area
          type="monotone"
          dataKey="revenue"
          stroke="#d4a73d"
          strokeWidth={2}
          fill="url(#revFill)"
          dot={showPoint ? { r: 4, fill: '#d4a73d' } : false}
          activeDot={{ r: 4 }}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}
