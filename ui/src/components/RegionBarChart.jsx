import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell } from 'recharts';

const COLORS = ['#d4a73d', '#3fa796', '#5b7fb0', '#8b93a1'];

function CustomTooltip({ active, payload }) {
  if (!active || !payload || !payload.length) return null;
  const p = payload[0].payload;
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
      <div style={{ color: 'var(--text-primary)', marginBottom: 4 }}>{p.name}</div>
      <div style={{ color: 'var(--accent-gold)' }}>{new Intl.NumberFormat('vi-VN').format(p.revenue)} đ</div>
      <div style={{ color: 'var(--text-muted)' }}>{p.orders} đơn</div>
    </div>
  );
}

export default function RegionBarChart({ data }) {
  if (!data.length) {
    return (
      <div style={{ height: 240, display: 'flex', alignItems: 'center', color: 'var(--text-muted)', fontSize: 13 }}>
        Chưa có dữ liệu khu vực từ database.
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={240}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 20, left: 8, bottom: 4 }}>
        <CartesianGrid stroke="var(--border-soft)" horizontal={false} />
        <XAxis
          type="number"
          tick={{ fill: 'var(--text-muted)', fontSize: 11, fontFamily: 'var(--font-mono)' }}
          axisLine={false}
          tickLine={false}
          tickFormatter={(v) => (v / 1_000_000).toFixed(0) + 'tr'}
        />
        <YAxis
          type="category"
          dataKey="name"
          tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
          axisLine={false}
          tickLine={false}
          width={70}
        />
        <Tooltip content={<CustomTooltip />} cursor={{ fill: 'rgba(255,255,255,0.03)' }} />
        <Bar dataKey="revenue" radius={[0, 4, 4, 0]} barSize={22}>
          {data.map((_, i) => (
            <Cell key={i} fill={COLORS[i % COLORS.length]} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
