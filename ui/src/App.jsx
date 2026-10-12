import { useEffect, useMemo, useState } from 'react';

import {
  Activity,
  AlertCircle,
  BarChart3,
  Database,
  FileText,
  LayoutDashboard,
  MapPin,
  Package,
  Receipt,
  RefreshCw,
  RotateCcw,
  Settings,
  ShoppingCart,
  TrendingUp,
  Wallet,
} from 'lucide-react';

import {
  fetchRevenueDashboard,
} from './services/dashboardApi';

import {
  analyzeIncident,
  fetchDemoEvents,
  fetchDemoTimeseries,
  fetchScenario,
  resetDemoData,
  setScenario,
} from './services/demoApi';

import {
  buildFullReport,
  runAnalysis,
} from './agent/analyzeAgent';

import KpiCard from './components/KpiCard';
import RevenueTrendChart from './components/RevenueTrendChart';
import RegionBarChart from './components/RegionBarChart';
import ProductDonut from './components/ProductDonut';
import TopProductsTable from './components/TopProductsTable';
import AgentPanel from './components/AgentPanel';

const DEFAULT_LOOKBACK_DAYS = 30;

const LOOKBACK_OPTIONS = [
  7,
  30,
  60,
  90,
  120,
  180,
  365,
];

const EMPTY_DASHBOARD = {
  daily: [],
  byRegion: [],
  byProduct: [],
  meta: {},
};

const NAV_ITEMS = [
  {
    key: 'dashboard',
    label: 'Tổng quan',
    icon: LayoutDashboard,
  },
  {
    key: 'live',
    label: 'Live Demo',
    icon: Activity,
  },
  {
    key: 'reports',
    label: 'Báo cáo',
    icon: BarChart3,
  },
  {
    key: 'region',
    label: 'Khu vực',
    icon: MapPin,
  },
  {
    key: 'product',
    label: 'Sản phẩm',
    icon: Package,
  },
  {
    key: 'settings',
    label: 'Cài đặt',
    icon: Settings,
  },
];

const SCENARIO_OPTIONS = [
  {
    mode: 'normal',
    label: 'Normal',
  },
  {
    mode: 'payment_failure',
    label: 'Payment spike',
  },
  {
    mode: 'invalid_data',
    label: 'Bad data',
  },
  {
    mode: 'late_event',
    label: 'Late events',
  },
  {
    mode: 'duplicate_event',
    label: 'Duplicates',
  },
];

export default function App() {
  const [active, setActive] =
    useState('dashboard');

  const [dashboard, setDashboard] =
    useState(EMPTY_DASHBOARD);

  const [status, setStatus] =
    useState('loading');

  const [error, setError] =
    useState('');

  const [refreshKey, setRefreshKey] =
    useState(0);

  const [lookbackDays, setLookbackDays] =
    useState(DEFAULT_LOOKBACK_DAYS);

  useEffect(() => {
    let ignore = false;

    async function loadDashboard() {
      setStatus('loading');
      setError('');

      try {
        const result =
          await fetchRevenueDashboard({
            lookbackDays,
          });

        if (!ignore) {
          setDashboard(result);
          setStatus('ready');
        }
      } catch (err) {
        if (!ignore) {
          setDashboard(EMPTY_DASHBOARD);

          setError(
            err instanceof Error
              ? err.message
              : 'Không thể tải dữ liệu dashboard.'
          );

          setStatus('error');
        }
      }
    }

    loadDashboard();

    return () => {
      ignore = true;
    };
  }, [refreshKey, lookbackDays]);

  const daily = dashboard.daily;
  const byRegion = dashboard.byRegion;
  const byProduct = dashboard.byProduct;

  const analysis = useMemo(
    () =>
      runAnalysis({
        daily,
        byRegion,
        byProduct,
      }),
    [
      daily,
      byRegion,
      byProduct,
    ]
  );

  const hasTransactions =
    analysis.totalOrders > 0;

  const activeLabel =
    NAV_ITEMS.find(
      (item) => item.key === active
    )?.label ?? 'Tổng quan';

  return (
    <div
      style={{
        display: 'flex',
        height: '100vh',
        fontFamily: 'var(--font-body)',
      }}
    >
      {/* SIDEBAR */}
      <aside
        style={{
          width: 72,
          flexShrink: 0,
          background: 'var(--bg-panel)',
          borderRight:
            '1px solid var(--border)',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          padding: '18px 0',
        }}
      >
        <div
          style={{
            width: 34,
            height: 34,
            borderRadius: 9,
            background:
              'linear-gradient(135deg, var(--accent-gold), var(--accent-teal))',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontFamily:
              'var(--font-display)',
            fontWeight: 700,
            fontSize: 15,
            color: '#12151a',
            marginBottom: 28,
          }}
        >
          Đ
        </div>

        <nav
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 6,
          }}
        >
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              onClick={() =>
                setActive(item.key)
              }
              title={item.label}
              aria-label={item.label}
              style={{
                width: 44,
                height: 44,
                borderRadius: 10,
                border: 'none',
                background:
                  active === item.key
                    ? 'var(--bg-panel-raised)'
                    : 'transparent',
                color:
                  active === item.key
                    ? 'var(--accent-gold)'
                    : 'var(--text-muted)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                cursor: 'pointer',
              }}
            >
              <item.icon size={18} />
            </button>
          ))}
        </nav>
      </aside>

      {/* MAIN */}
      <div
        style={{
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          minWidth: 0,
        }}
      >
        {/* HEADER */}
        <header
          style={{
            minHeight: 60,
            flexShrink: 0,
            borderBottom:
              '1px solid var(--border)',
            display: 'flex',
            alignItems: 'center',
            padding: '0 24px',
            gap: 16,
          }}
        >
          <div
            style={{
              fontFamily:
                'var(--font-display)',
              fontSize: 14,
              color: 'var(--text-secondary)',
            }}
          >
            {activeLabel}
          </div>

          <div
            style={{
              marginLeft: 'auto',
              display: 'flex',
              alignItems: 'center',
              gap: 10,
            }}
          >
            {/* LOOKBACK SELECTOR */}
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                background: 'var(--bg-panel-raised)',
                border: '1px solid var(--border)',
                borderRadius: 7,
                padding: '4px 10px',
              }}
            >
              <input
                type="number"
                min="1"
                value={lookbackDays}
                onChange={(event) => {
                  const val = event.target.value;
                  // Cho phép người dùng gõ số tùy ý, nếu rỗng thì lưu chuỗi rỗng tạm thời
                  setLookbackDays(val === '' ? '' : Number(val));
                }}
                onBlur={() => {
                  // Nếu người dùng click ra ngoài mà để trống hoặc <= 0, trả về mặc định
                  if (!lookbackDays || lookbackDays < 1) {
                    setLookbackDays(DEFAULT_LOOKBACK_DAYS);
                  }
                }}
                disabled={status === 'loading'}
                aria-label="Khoảng thời gian dashboard"
                style={{
                  background: 'transparent',
                  color: 'var(--accent-gold)',
                  border: 'none',
                  width: 45,
                  fontSize: 13,
                  fontWeight: 600,
                  outline: 'none',
                  textAlign: 'right',
                }}
              />
              <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>ngày</span>
            </div>

            {/* SOURCE */}
            <span
              className="mono"
              style={{
                fontSize: 11.5,
                color:
                  'var(--text-muted)',
                border:
                  '1px solid var(--border)',
                borderRadius: 6,
                padding: '5px 10px',
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
              }}
            >
              <Database size={12} />

              {dashboard.meta.source ||
                'agent dashboard api'}
            </span>

            {/* REFRESH */}
            <button
              onClick={() =>
                setRefreshKey(
                  (key) => key + 1
                )
              }
              disabled={status === 'loading'}
              title="Tải lại dữ liệu"
              aria-label="Tải lại dữ liệu"
              style={{
                width: 32,
                height: 32,
                borderRadius: 8,
                border:
                  '1px solid var(--border)',
                background:
                  'var(--bg-panel-raised)',
                color:
                  'var(--text-secondary)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                cursor:
                  status === 'loading'
                    ? 'default'
                    : 'pointer',
                opacity:
                  status === 'loading'
                    ? 0.6
                    : 1,
              }}
            >
              <RefreshCw size={14} />
            </button>

            <div
              style={{
                width: 32,
                height: 32,
                borderRadius: '50%',
                background:
                  'var(--bg-panel-raised)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: 12,
                fontWeight: 600,
                color:
                  'var(--text-secondary)',
              }}
            >
              QT
            </div>
          </div>
        </header>

        {/* CONTENT */}
        <main
          style={{
            flex: 1,
            minHeight: 0,
            display: 'grid',
            gridTemplateColumns:
              'minmax(0, 1fr) 360px',
            gap: 20,
            padding: 20,
          }}
        >
          <div
            style={{
              minWidth: 0,
              overflowY: 'auto',
              display: 'flex',
              flexDirection: 'column',
              gap: 16,
              paddingRight: 4,
            }}
          >
            <DashboardStatus
              status={status}
              error={error}
              hasTransactions={hasTransactions}
              onRetry={() =>
                setRefreshKey(
                  (key) => key + 1
                )
              }
            />

            {active === 'dashboard' && (
              <DashboardOverview
                analysis={analysis}
                daily={daily}
                byRegion={byRegion}
                byProduct={byProduct}
                hasTransactions={
                  hasTransactions
                }
                lookbackDays={lookbackDays}
              />
            )}

            {active === 'live' && (
              <LiveDemoView />
            )}

            {active === 'reports' && (
              <ReportsView
                analysis={analysis}
                hasTransactions={
                  hasTransactions
                }
              />
            )}

            {active === 'region' && (
              <RegionView
                byRegion={byRegion}
                analysis={analysis}
                hasTransactions={
                  hasTransactions
                }
              />
            )}

            {active === 'product' && (
              <ProductView
                byProduct={byProduct}
                analysis={analysis}
              />
            )}

            {active === 'settings' && (
              <SettingsView
                dashboard={dashboard}
                status={status}
                lookbackDays={lookbackDays}
                onRefresh={() =>
                  setRefreshKey(
                    (key) => key + 1
                  )
                }
              />
            )}
          </div>

          {/* AGENT */}
          <div
            style={{
              minHeight: 0,
            }}
          >
            <AgentPanel
              analysis={analysis}
              daily={daily}
              byRegion={byRegion}
              byProduct={byProduct}
              lookbackDays={lookbackDays}
            />
          </div>
        </main>
      </div>
    </div>
  );
}

function DashboardStatus({
  status,
  error,
  hasTransactions,
  onRetry,
}) {
  if (status === 'error') {
    return (
      <SystemNotice
        tone="error"
        title="Không tải được dữ liệu"
        message={error}
        actionLabel="Thử lại"
        onAction={onRetry}
      />
    );
  }

  if (!hasTransactions) {
    return (
      <SystemNotice
        title={
          status === 'loading'
            ? 'Đang tải dữ liệu từ database'
            : 'Chưa có giao dịch thành công'
        }
        message={
          status === 'loading'
            ? 'Đang tải dữ liệu.'
            : 'Chưa tìm thấy đơn payment_status = success trong khoảng thời gian này.'
        }
      />
    );
  }

  return null;
}

function DashboardOverview({
  analysis,
  daily,
  byRegion,
  byProduct,
  hasTransactions,
  lookbackDays,
}) {
  return (
    <>
      <KpiGrid
        analysis={analysis}
        hasTransactions={hasTransactions}
      />

      <DashboardPanel>
        <PanelTitle
          title="Xu hướng doanh thu theo ngày"
          subtitle={`${lookbackDays} ngày gần nhất`}
        />

        <RevenueTrendChart data={daily} />
      </DashboardPanel>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns:
            '1fr 1fr',
          gap: 16,
        }}
      >
        <DashboardPanel>
          <PanelTitle
            title="Doanh thu theo khu vực"
            subtitle={
              hasTransactions
                ? `${analysis.topRegion.name} dẫn đầu`
                : 'Chờ dữ liệu'
            }
          />

          <RegionBarChart
            data={byRegion}
          />
        </DashboardPanel>

        <DashboardPanel>
          <PanelTitle
            title="Tỷ trọng theo danh mục"
            subtitle={`${byProduct.length} danh mục`}
          />

          <ProductDonut
            data={byProduct}
          />
        </DashboardPanel>
      </div>

      <DashboardPanel>
        <PanelTitle
          title="Danh mục theo doanh thu"
          subtitle="Xếp hạng từ dữ liệu DB"
        />

        <TopProductsTable
          data={byProduct}
        />
      </DashboardPanel>
    </>
  );
}

function LiveDemoView() {
  const [scenario, setScenarioState] =
    useState('unknown');
  const [events, setEvents] =
    useState([]);
  const [series, setSeries] =
    useState([]);
  const [incident, setIncident] =
    useState(null);
  const [status, setStatus] =
    useState('loading');
  const [error, setError] =
    useState('');

  async function loadLiveData() {
    try {
      const [
        scenarioPayload,
        eventsPayload,
        seriesPayload,
      ] = await Promise.all([
        fetchScenario(),
        fetchDemoEvents({
          limit: 25,
          lookbackMinutes: 15,
        }),
        fetchDemoTimeseries({
          lookbackMinutes: 15,
        }),
      ]);

      setScenarioState(
        scenarioPayload.mode || 'unknown'
      );
      setEvents(eventsPayload.items || []);
      setSeries(seriesPayload.items || []);
      setStatus('ready');
      setError('');
    } catch (err) {
      setStatus('error');
      setError(
        err instanceof Error
          ? err.message
          : 'Live demo API unavailable.'
      );
    }
  }

  useEffect(() => {
    let cancelled = false;

    async function load() {
      if (!cancelled) {
        await loadLiveData();
      }
    }

    load();
    const timer = setInterval(load, 5000);

    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);

  async function changeScenario(mode) {
    setStatus('loading');
    setError('');

    try {
      const payload = await setScenario(mode);
      setScenarioState(payload.mode || mode);
      await loadLiveData();
    } catch (err) {
      setStatus('error');
      setError(
        err instanceof Error
          ? err.message
          : 'Cannot update scenario.'
      );
    }
  }

  async function handleReset() {
    setStatus('loading');
    setError('');

    try {
      await resetDemoData();
      setIncident(null);
      await loadLiveData();
    } catch (err) {
      setStatus('error');
      setError(
        err instanceof Error
          ? err.message
          : 'Cannot reset demo data.'
      );
    }
  }

  async function handleAnalyze() {
    setStatus('loading');
    setError('');

    try {
      const result = await analyzeIncident({
        alertType: scenario,
        lookbackMinutes: 15,
      });
      setIncident(result);
      await loadLiveData();
    } catch (err) {
      setStatus('error');
      setError(
        err instanceof Error
          ? err.message
          : 'Cannot generate incident report.'
      );
    }
  }

  const totals = series.reduce(
    (acc, point) => ({
      total: acc.total + Number(point.total || 0),
      failed: acc.failed + Number(point.failed || 0),
      invalid:
        acc.invalid + Number(point.invalid || 0),
      highRisk:
        acc.highRisk +
        Number(point.high_risk || 0),
    }),
    {
      total: 0,
      failed: 0,
      invalid: 0,
      highRisk: 0,
    }
  );

  const failureRate =
    totals.total > 0
      ? (totals.failed / totals.total) * 100
      : 0;

  return (
    <>
      {status === 'error' && (
        <SystemNotice
          tone="error"
          title="Live demo API error"
          message={error}
          actionLabel="Retry"
          onAction={loadLiveData}
        />
      )}

      <DashboardPanel>
        <PanelTitle
          title="Live Demo Control"
          subtitle={`Scenario: ${scenario}`}
        />

        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: 8,
          }}
        >
          {SCENARIO_OPTIONS.map((option) => (
            <button
              key={option.mode}
              onClick={() =>
                changeScenario(option.mode)
              }
              disabled={status === 'loading'}
              style={{
                border:
                  scenario === option.mode
                    ? '1px solid var(--accent-teal)'
                    : '1px solid var(--border)',
                background:
                  scenario === option.mode
                    ? 'rgba(63,167,150,0.14)'
                    : 'var(--bg-panel-raised)',
                color:
                  scenario === option.mode
                    ? 'var(--accent-teal)'
                    : 'var(--text-secondary)',
                borderRadius: 8,
                padding: '8px 11px',
                cursor: 'pointer',
              }}
            >
              {option.label}
            </button>
          ))}

          <button
            onClick={handleAnalyze}
            disabled={status === 'loading'}
            style={{
              marginLeft: 'auto',
              border:
                '1px solid var(--accent-gold-dim)',
              background:
                'rgba(212,167,61,0.1)',
              color: 'var(--accent-gold)',
              borderRadius: 8,
              padding: '8px 11px',
              cursor: 'pointer',
            }}
          >
            Analyze
          </button>

          <button
            onClick={handleReset}
            disabled={status === 'loading'}
            title="Reset demo data"
            aria-label="Reset demo data"
            style={{
              width: 36,
              border:
                '1px solid var(--border)',
              background:
                'var(--bg-panel-raised)',
              color: 'var(--text-secondary)',
              borderRadius: 8,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              cursor: 'pointer',
            }}
          >
            <RotateCcw size={14} />
          </button>
        </div>
      </DashboardPanel>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns:
            'repeat(auto-fit, minmax(160px, 1fr))',
          gap: 14,
        }}
      >
        <MiniMetric
          label="Events 15m"
          value={totals.total.toLocaleString('vi-VN')}
        />
        <MiniMetric
          label="Failed payments"
          value={`${failureRate.toFixed(1)}%`}
        />
        <MiniMetric
          label="Invalid events"
          value={totals.invalid.toLocaleString(
            'vi-VN'
          )}
        />
        <MiniMetric
          label="High risk"
          value={totals.highRisk.toLocaleString(
            'vi-VN'
          )}
        />
      </div>

      <DashboardPanel>
        <PanelTitle
          title="Realtime Buckets"
          subtitle="last 15 minutes"
        />

        <div
          style={{
            display: 'grid',
            gridTemplateColumns:
              `repeat(${Math.max(series.length, 1)}, minmax(18px, 1fr))`,
            alignItems: 'end',
            gap: 5,
            height: 150,
          }}
        >
          {series.map((point) => {
            const maxValue = Math.max(
              ...series.map((item) =>
                Number(item.total || 0)
              ),
              1
            );
            const height =
              (Number(point.total || 0) /
                maxValue) *
              100;

            return (
              <div
                key={point.bucket}
                title={`${point.bucket}: ${point.total} events`}
                style={{
                  height: `${Math.max(height, 4)}%`,
                  background:
                    Number(point.invalid || 0) > 0
                      ? 'var(--accent-red)'
                      : Number(point.failed || 0) > 0
                        ? 'var(--accent-gold)'
                        : 'var(--accent-teal)',
                  borderRadius: 4,
                  opacity: 0.86,
                }}
              />
            );
          })}
        </div>
      </DashboardPanel>

      <DashboardPanel>
        <PanelTitle
          title="Recent Events"
          subtitle={`${events.length} rows`}
        />

        <div
          style={{
            overflowX: 'auto',
          }}
        >
          <table
            style={{
              width: '100%',
              borderCollapse: 'collapse',
              fontSize: 12.5,
            }}
          >
            <thead>
              <tr>
                {[
                  'Event',
                  'Status',
                  'Method',
                  'Risk',
                  'Validation',
                  'Observed',
                ].map((header) => (
                  <th
                    key={header}
                    style={{
                      textAlign: 'left',
                      color: 'var(--text-muted)',
                      fontWeight: 500,
                      padding: '0 8px 10px',
                      borderBottom:
                        '1px solid var(--border)',
                    }}
                  >
                    {header}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody>
              {events.map((event) => (
                <tr
                  key={`${event.event_id}-${event.observed_at}`}
                  style={{
                    borderBottom:
                      '1px solid var(--border-soft)',
                  }}
                >
                  <td className="mono" style={{ padding: 8 }}>
                    {event.event_id}
                  </td>
                  <td style={{ padding: 8 }}>
                    {event.payment_status || 'N/A'}
                  </td>
                  <td style={{ padding: 8 }}>
                    {event.payment_method || 'N/A'}
                  </td>
                  <td style={{ padding: 8 }}>
                    {event.risk_level || '-'}
                  </td>
                  <td style={{ padding: 8 }}>
                    {event.validation_status}
                  </td>
                  <td
                    className="mono"
                    style={{
                      padding: 8,
                      color: 'var(--text-muted)',
                    }}
                  >
                    {event.observed_at
                      ? new Date(
                        event.observed_at
                      ).toLocaleTimeString(
                        'vi-VN'
                      )
                      : '-'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </DashboardPanel>

      {incident && (
        <DashboardPanel>
          <PanelTitle
            title="Latest Incident"
            subtitle={incident.severity || 'unknown'}
          />

          <pre
            className="mono"
            style={{
              margin: 0,
              whiteSpace: 'pre-wrap',
              color: 'var(--text-secondary)',
              fontSize: 12.5,
              lineHeight: 1.7,
            }}
          >
            {JSON.stringify(
              {
                summary: incident.summary,
                suspected_cause:
                  incident.suspected_cause,
                recommendation:
                  incident.recommendation,
              },
              null,
              2
            )}
          </pre>
        </DashboardPanel>
      )}
    </>
  );
}

function KpiGrid({
  analysis,
  hasTransactions,
}) {
  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns:
          'repeat(auto-fit, minmax(180px, 1fr))',
        gap: 14,
      }}
    >
      <KpiCard
        label="Tổng doanh thu"
        value={analysis.fmtVND(
          analysis.totalRevenue
        )}
        icon={Wallet}
        accent="gold"
      />

      <KpiCard
        label="Đơn đã thanh toán"
        value={analysis.totalOrders.toLocaleString(
          'vi-VN'
        )}
        icon={ShoppingCart}
        accent="teal"
      />

      <KpiCard
        label="Giá trị đơn TB"
        value={analysis.fmtVND(
          Math.round(analysis.aov)
        )}
        icon={Receipt}
        accent="gold"
      />

      <KpiCard
        label="Tăng trưởng"
        value={analysis.fmtPct(
          analysis.momGrowth
        )}
        delta={
          hasTransactions
            ? analysis.momGrowth
            : undefined
        }
        icon={TrendingUp}
        accent={
          analysis.momGrowth >= 0
            ? 'teal'
            : 'red'
        }
      />
    </div>
  );
}

function ReportsView({
  analysis,
  hasTransactions,
}) {
  const report = useMemo(
    () => buildFullReport(analysis),
    [analysis]
  );

  return (
    <>
      <KpiGrid
        analysis={analysis}
        hasTransactions={hasTransactions}
      />

      <DashboardPanel>
        <PanelTitle
          title="Báo cáo điều hành"
          subtitle="Tạo từ dữ liệu hiện tại"
        />

        <pre
          className="mono"
          style={{
            margin: 0,
            maxHeight: 520,
            overflow: 'auto',
            border:
              '1px solid var(--border)',
            borderRadius: 8,
            background:
              'var(--bg-panel-alt)',
            color:
              'var(--text-secondary)',
            padding: '16px 18px',
            fontSize: 12.5,
            lineHeight: 1.7,
            whiteSpace: 'pre-wrap',
          }}
        >
          {report}
        </pre>
      </DashboardPanel>
    </>
  );
}

function RegionView({
  byRegion,
  analysis,
  hasTransactions,
}) {
  return (
    <>
      <div
        style={{
          display: 'grid',
          gridTemplateColumns:
            'repeat(auto-fit, minmax(180px, 1fr))',
          gap: 14,
        }}
      >
        <MiniMetric
          label="Số khu vực có doanh thu"
          value={byRegion.length.toLocaleString(
            'vi-VN'
          )}
        />

        <MiniMetric
          label="Khu vực dẫn đầu"
          value={analysis.topRegion.name}
        />

        <MiniMetric
          label="Khu vực cần theo dõi"
          value={
            analysis.laggingRegion.name
          }
        />
      </div>

      <DashboardPanel>
        <PanelTitle
          title="Hiệu suất khu vực"
          subtitle={
            hasTransactions
              ? `${analysis.topRegion.name} dẫn đầu`
              : 'Chờ dữ liệu'
          }
        />

        <RegionBarChart
          data={byRegion}
        />
      </DashboardPanel>

      <DashboardPanel>
        <PanelTitle
          title="Bảng khu vực"
          subtitle="Doanh thu và đơn đã thanh toán"
        />

        <MetricTable
          rows={byRegion}
          firstColumn="Khu vực"
          analysis={analysis}
        />
      </DashboardPanel>
    </>
  );
}

function ProductView({
  byProduct,
  analysis,
}) {
  return (
    <>
      <div
        style={{
          display: 'grid',
          gridTemplateColumns:
            'repeat(auto-fit, minmax(180px, 1fr))',
          gap: 14,
        }}
      >
        <MiniMetric
          label="Số danh mục"
          value={byProduct.length.toLocaleString(
            'vi-VN'
          )}
        />

        <MiniMetric
          label="Danh mục dẫn đầu"
          value={analysis.topProduct.name}
        />

        <MiniMetric
          label="Lợi nhuận ước tính"
          value={analysis.fmtVND(
            Math.round(
              analysis.totalProfit
            )
          )}
        />
      </div>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns:
            'repeat(auto-fit, minmax(320px, 1fr))',
          gap: 16,
        }}
      >
        <DashboardPanel>
          <PanelTitle
            title="Tỷ trọng danh mục"
            subtitle="Theo doanh thu"
          />

          <ProductDonut
            data={byProduct}
          />
        </DashboardPanel>

        <DashboardPanel>
          <PanelTitle
            title="Xếp hạng danh mục"
            subtitle="Doanh thu giảm dần"
          />

          <TopProductsTable
            data={byProduct}
          />
        </DashboardPanel>
      </div>
    </>
  );
}

function SettingsView({
  dashboard,
  status,
  lookbackDays,
  onRefresh,
}) {
  const rows = [
    [
      'Trạng thái tải dữ liệu',
      status,
    ],
    [
      'Nguồn backend',
      dashboard.meta.source ||
      'agent dashboard api',
    ],
    [
      'Endpoint',
      '/dashboard/revenue',
    ],
    [
      'Khoảng thời gian',
      `${lookbackDays} ngày`,
    ],
    [
      'Bộ lọc doanh thu',
      dashboard.meta.revenue_filter ||
      "payment_status = 'success'",
    ],
    [
      'Ghi chú lợi nhuận',
      dashboard.meta.profit_note ||
      'Ước tính theo biên lợi nhuận danh mục.',
    ],
  ];

  return (
    <DashboardPanel>
      <PanelTitle
        title="Cấu hình dữ liệu"
        subtitle="Nguồn dashboard hiện tại"
      />

      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          gap: 10,
        }}
      >
        {rows.map(
          ([label, value]) => (
            <div
              key={label}
              style={{
                display: 'grid',
                gridTemplateColumns:
                  '180px minmax(0, 1fr)',
                gap: 16,
                padding: '11px 0',
                borderBottom:
                  '1px solid var(--border-soft)',
                fontSize: 13,
              }}
            >
              <span
                style={{
                  color:
                    'var(--text-muted)',
                }}
              >
                {label}
              </span>

              <span
                className="mono"
                style={{
                  color:
                    'var(--text-secondary)',
                  overflowWrap:
                    'anywhere',
                }}
              >
                {value}
              </span>
            </div>
          )
        )}
      </div>

      <button
        onClick={onRefresh}
        style={{
          marginTop: 18,
          display: 'inline-flex',
          alignItems: 'center',
          gap: 8,
          border:
            '1px solid var(--border)',
          background:
            'var(--bg-panel-raised)',
          color:
            'var(--text-secondary)',
          borderRadius: 8,
          padding: '9px 12px',
          cursor: 'pointer',
        }}
      >
        <RefreshCw size={14} />

        Tải lại dữ liệu
      </button>
    </DashboardPanel>
  );
}

function DashboardPanel({
  children,
}) {
  return (
    <div
      style={{
        background:
          'var(--bg-panel)',
        border:
          '1px solid var(--border)',
        borderRadius:
          'var(--radius-md)',
        padding: '18px 20px',
      }}
    >
      {children}
    </div>
  );
}

function PanelTitle({
  title,
  subtitle,
}) {
  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'baseline',
        justifyContent: 'space-between',
        gap: 12,
        marginBottom: 14,
      }}
    >
      <span
        style={{
          fontFamily:
            'var(--font-display)',
          fontSize: 14.5,
          fontWeight: 600,
        }}
      >
        {title}
      </span>

      <span
        className="mono"
        style={{
          fontSize: 11,
          color:
            'var(--text-muted)',
          textAlign: 'right',
        }}
      >
        {subtitle}
      </span>
    </div>
  );
}

function MiniMetric({
  label,
  value,
}) {
  return (
    <div
      style={{
        background:
          'var(--bg-panel)',
        border:
          '1px solid var(--border)',
        borderRadius:
          'var(--radius-md)',
        padding: '15px 16px',
        minWidth: 0,
      }}
    >
      <div
        style={{
          color:
            'var(--text-muted)',
          fontSize: 12,
          marginBottom: 8,
        }}
      >
        {label}
      </div>

      <div
        className="mono"
        style={{
          color:
            'var(--text-primary)',
          fontSize: 18,
          fontWeight: 600,
          overflow: 'hidden',
          textOverflow: 'ellipsis',
          whiteSpace: 'nowrap',
        }}
      >
        {value}
      </div>
    </div>
  );
}

function MetricTable({
  rows,
  firstColumn,
  analysis,
}) {
  if (!rows.length) {
    return (
      <div
        style={{
          color:
            'var(--text-muted)',
          fontSize: 13,
          padding: '18px 0',
        }}
      >
        Chưa có dữ liệu từ database
        trong khoảng thời gian này.
      </div>
    );
  }

  return (
    <table
      style={{
        width: '100%',
        borderCollapse: 'collapse',
        fontSize: 13,
      }}
    >
      <thead>
        <tr>
          {[
            firstColumn,
            'Đơn hàng',
            'Doanh thu',
            'Tỷ trọng',
          ].map((header, index) => (
            <th
              key={header}
              style={{
                textAlign:
                  index === 0
                    ? 'left'
                    : 'right',
                color:
                  'var(--text-muted)',
                fontWeight: 500,
                fontSize: 11,
                textTransform:
                  'uppercase',
                padding:
                  '0 8px 10px',
                borderBottom:
                  '1px solid var(--border)',
              }}
            >
              {header}
            </th>
          ))}
        </tr>
      </thead>

      <tbody>
        {rows.map((row) => {
          const share =
            analysis.totalRevenue > 0
              ? (row.revenue /
                analysis.totalRevenue) *
              100
              : 0;

          return (
            <tr
              key={row.name}
              style={{
                borderBottom:
                  '1px solid var(--border-soft)',
              }}
            >
              <td
                style={{
                  padding:
                    '10px 8px',
                  color:
                    'var(--text-primary)',
                }}
              >
                {row.name}
              </td>

              <td
                className="mono"
                style={{
                  padding:
                    '10px 8px',
                  textAlign: 'right',
                  color:
                    'var(--text-secondary)',
                }}
              >
                {row.orders.toLocaleString(
                  'vi-VN'
                )}
              </td>

              <td
                className="mono"
                style={{
                  padding:
                    '10px 8px',
                  textAlign: 'right',
                  color:
                    'var(--accent-gold)',
                }}
              >
                {analysis.fmtVND(
                  row.revenue
                )}
              </td>

              <td
                className="mono"
                style={{
                  padding:
                    '10px 8px',
                  textAlign: 'right',
                  color:
                    'var(--text-muted)',
                }}
              >
                {share.toFixed(1)}%
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function SystemNotice({
  tone = 'info',
  title,
  message,
  actionLabel,
  onAction,
}) {
  const isError =
    tone === 'error';

  return (
    <div
      style={{
        border: `1px solid ${isError
          ? 'var(--accent-red-dim)'
          : 'var(--border)'
          }`,
        background: isError
          ? 'rgba(229,72,77,0.08)'
          : 'var(--bg-panel)',
        borderRadius:
          'var(--radius-md)',
        padding: '14px 16px',
        display: 'flex',
        alignItems: 'center',
        gap: 12,
      }}
    >
      {isError ? (
        <AlertCircle
          size={18}
          color="var(--accent-red)"
        />
      ) : (
        <FileText
          size={18}
          color="var(--accent-teal)"
        />
      )}

      <div style={{ minWidth: 0 }}>
        <div
          style={{
            fontSize: 13.5,
            fontWeight: 600,
            color:
              'var(--text-primary)',
          }}
        >
          {title}
        </div>

        <div
          style={{
            fontSize: 12.5,
            color:
              'var(--text-muted)',
            marginTop: 3,
          }}
        >
          {message}
        </div>
      </div>

      {actionLabel && (
        <button
          onClick={onAction}
          style={{
            marginLeft: 'auto',
            border:
              '1px solid var(--border)',
            background:
              'var(--bg-panel-raised)',
            color:
              'var(--text-secondary)',
            borderRadius: 7,
            padding: '7px 10px',
            cursor: 'pointer',
          }}
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}
