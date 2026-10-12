import { lazy, Suspense, useEffect, useState } from 'react';

import {
  canAccessOps,
  getOpsSession,
} from './services/opsAuth';

const MonitoringApp = lazy(() => import('./App'));
const MarketplaceApp = lazy(() => import('./commerce/MarketplaceApp'));

function OpsAccessGate() {
  const [session, setSession] = useState(() => getOpsSession());

  useEffect(() => {
    const syncSession = () => setSession(getOpsSession());

    window.addEventListener('commerce-session', syncSession);
    window.addEventListener('storage', syncSession);

    return () => {
      window.removeEventListener('commerce-session', syncSession);
      window.removeEventListener('storage', syncSession);
    };
  }, []);

  if (canAccessOps(session)) {
    return <MonitoringApp />;
  }

  const isLoggedIn = Boolean(session?.user);

  return (
    <main
      style={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        padding: 24,
        background: '#0f172a',
        color: '#e5e7eb',
        fontFamily: 'Inter, system-ui, sans-serif',
      }}
    >
      <section
        style={{
          width: 'min(440px, 100%)',
          border: '1px solid rgba(148, 163, 184, 0.35)',
          borderRadius: 12,
          background: '#111827',
          padding: 28,
          boxShadow: '0 24px 80px rgba(0, 0, 0, 0.35)',
        }}
      >
        <p
          style={{
            margin: '0 0 10px',
            color: '#38bdf8',
            fontSize: 12,
            fontWeight: 700,
            letterSpacing: 0.4,
            textTransform: 'uppercase',
          }}
        >
          Ops access required
        </p>

        <h1
          style={{
            margin: '0 0 12px',
            fontSize: 26,
            lineHeight: 1.2,
          }}
        >
          Bạn không có quyền truy cập khu vực giám sát
        </h1>

        <p
          style={{
            margin: '0 0 22px',
            color: '#cbd5e1',
            lineHeight: 1.6,
          }}
        >
          {isLoggedIn
            ? 'Tài khoản hiện tại chưa thuộc nhóm admin hoặc staff.'
            : 'Vui lòng đăng nhập bằng tài khoản admin hoặc staff để mở Operations UI.'}
        </p>

        <div
          style={{
            display: 'flex',
            gap: 10,
            flexWrap: 'wrap',
          }}
        >
          <button
            type="button"
            onClick={() => window.location.assign('/admin')}
            style={{
              border: 'none',
              borderRadius: 8,
              background: '#38bdf8',
              color: '#082f49',
              padding: '10px 14px',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            Đăng nhập admin
          </button>

          <button
            type="button"
            onClick={() => window.location.assign('/')}
            style={{
              border: '1px solid rgba(148, 163, 184, 0.45)',
              borderRadius: 8,
              background: 'transparent',
              color: '#e5e7eb',
              padding: '10px 14px',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            Về trang chính
          </button>
        </div>
      </section>
    </main>
  );
}

export default function RootApp() {
  return (
    <Suspense
      fallback={
        <div style={{ padding: 32, fontFamily: 'sans-serif' }}>
          Đang tải ứng dụng...
        </div>
      }
    >
      {window.location.pathname.startsWith('/ops') ? (
        <OpsAccessGate />
      ) : (
        <MarketplaceApp />
      )}
    </Suspense>
  );
}
