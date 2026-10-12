export default function KpiCard({ label, value, delta, accent = 'gold', icon: Icon }) {
  const accentColor = accent === 'teal' ? 'var(--accent-teal)' : accent === 'red' ? 'var(--accent-red)' : 'var(--accent-gold)';
  const positive = delta === undefined ? null : delta >= 0;

  return (
    <div
      style={{
        background: 'var(--bg-panel)',
        border: '1px solid var(--border)',
        borderRadius: 'var(--radius-md)',
        padding: '18px 20px',
        display: 'flex',
        flexDirection: 'column',
        gap: 10,
        minWidth: 0,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <span
          style={{
            fontSize: 12,
            letterSpacing: 0,
            textTransform: 'uppercase',
            color: 'var(--text-muted)',
            fontFamily: 'var(--font-body)',
          }}
        >
          {label}
        </span>
        {Icon && <Icon size={16} color={accentColor} strokeWidth={2} />}
      </div>
      <div
        className="mono"
        style={{
          fontSize: 26,
          fontWeight: 600,
          color: 'var(--text-primary)',
          overflow: 'hidden',
          textOverflow: 'ellipsis',
          whiteSpace: 'nowrap',
        }}
      >
        {value}
      </div>
      {delta !== undefined && (
        <div
          className="mono"
          style={{
            fontSize: 13,
            color: positive ? 'var(--accent-teal)' : 'var(--accent-red)',
          }}
        >
          {positive ? '▲' : '▼'} {Math.abs(delta).toFixed(1)}% so với nửa đầu kỳ
        </div>
      )}
    </div>
  );
}
