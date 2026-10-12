import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from 'recharts';

const COLORS = ['#d4a73d', '#3fa796', '#5b7fb0', '#c96b4c', '#8b93a1'];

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
    </div>
  );
}

export default function ProductDonut({ data }) {
  const total = data.reduce((s, d) => s + d.revenue, 0);

  if (!data.length || total <= 0) {
    return (
      <div style={{ height: 150, display: 'flex', alignItems: 'center', color: 'var(--text-muted)', fontSize: 13 }}>
        Chưa có dữ liệu danh mục từ database.
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
      <div style={{ width: 150, height: 150, flexShrink: 0 }}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="revenue"
              nameKey="name"
              innerRadius={45}
              outerRadius={70}
              stroke="var(--bg-panel)"
              strokeWidth={2}
            >
              {data.map((_, i) => (
                <Cell key={i} fill={COLORS[i % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip content={<CustomTooltip />} />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, flex: 1, minWidth: 0 }}>
        {data.map((d, i) => (
          <div key={d.name} style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
            <span
              style={{
                width: 9,
                height: 9,
                borderRadius: 2,
                background: COLORS[i % COLORS.length],
                flexShrink: 0,
              }}
            />
            <span style={{ color: 'var(--text-secondary)', flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              {d.name}
            </span>
            <span className="mono" style={{ color: 'var(--text-muted)' }}>
              {((d.revenue / total) * 100).toFixed(0)}%
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
