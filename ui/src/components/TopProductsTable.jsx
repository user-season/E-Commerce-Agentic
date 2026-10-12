export default function TopProductsTable({ data }) {
  if (!data.length) {
    return (
      <div style={{ color: 'var(--text-muted)', fontSize: 13, padding: '18px 0' }}>
        Chưa có dữ liệu sản phẩm từ database trong khoảng thời gian này.
      </div>
    );
  }

  const max = Math.max(...data.map((d) => d.revenue), 1);
  return (
    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
      <thead>
        <tr>
          {['#', 'Sản phẩm', 'Đơn hàng', 'Doanh thu', ''].map((h, i) => (
            <th
              key={i}
              style={{
                textAlign: i === 0 || i === 2 || i === 3 ? 'right' : 'left',
                color: 'var(--text-muted)',
                fontWeight: 500,
                fontSize: 11,
                textTransform: 'uppercase',
                letterSpacing: 0,
                padding: '0 8px 10px',
                borderBottom: '1px solid var(--border)',
              }}
            >
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {data.map((p, i) => (
          <tr key={p.name} style={{ borderBottom: '1px solid var(--border-soft)' }}>
            <td className="mono" style={{ padding: '10px 8px', textAlign: 'right', color: 'var(--text-muted)' }}>
              {i + 1}
            </td>
            <td style={{ padding: '10px 8px', color: 'var(--text-primary)' }}>{p.name}</td>
            <td className="mono" style={{ padding: '10px 8px', textAlign: 'right', color: 'var(--text-secondary)' }}>
              {p.orders.toLocaleString('vi-VN')}
            </td>
            <td className="mono" style={{ padding: '10px 8px', textAlign: 'right', color: 'var(--accent-gold)' }}>
              {new Intl.NumberFormat('vi-VN').format(p.revenue)} đ
            </td>
            <td style={{ padding: '10px 8px', width: 90 }}>
              <div style={{ background: 'var(--border-soft)', borderRadius: 4, height: 5, overflow: 'hidden' }}>
                <div
                  style={{
                    width: `${(p.revenue / max) * 100}%`,
                    height: '100%',
                    background: 'var(--accent-teal)',
                  }}
                />
              </div>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
