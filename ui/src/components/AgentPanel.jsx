import { useEffect, useRef, useState } from 'react';
import {
  Sparkles,
  TrendingUp,
  MapPin,
  Package,
  AlertTriangle,
  FileText,
  Download,
  X,
  Send,
} from 'lucide-react';

import { buildFullReport } from '../agent/analyzeAgent';
import { askAgent } from '../services/agentApi';

const QUICK_ACTIONS = [
  {
    key: 'trend',
    label: 'Xu hướng doanh thu',
    icon: TrendingUp,
    question:
      'Hãy phân tích xu hướng doanh thu trong khoảng thời gian hiện tại. Cho biết xu hướng chính, thời điểm tốt nhất và điểm bất thường nếu có.',
  },
  {
    key: 'region',
    label: 'So sánh khu vực',
    icon: MapPin,
    question:
      'Hãy so sánh doanh thu giữa các khu vực và cho biết khu vực dẫn đầu, khu vực yếu nhất và nguyên nhân có thể quan sát từ dữ liệu.',
  },
  {
    key: 'product',
    label: 'Sản phẩm nổi bật',
    icon: Package,
    question:
      'Hãy phân tích các sản phẩm hoặc danh mục nổi bật theo doanh thu và đơn hàng. Cho biết sản phẩm nào đang đóng góp nhiều nhất.',
  },
  {
    key: 'anomaly',
    label: 'Phát hiện bất thường',
    icon: AlertTriangle,
    question:
      'Hãy kiểm tra dữ liệu hiện tại để tìm các dấu hiệu bất thường về doanh thu, đơn hàng hoặc khu vực/sản phẩm.',
  },
];

function TypedLine({ text, speed = 12 }) {
  const [shown, setShown] = useState('');

  useEffect(() => {
    let index = 0;

    setShown('');

    const timer = setInterval(() => {
      index += 2;

      setShown(text.slice(0, index));

      if (index >= text.length) {
        clearInterval(timer);
      }
    }, speed);

    return () => clearInterval(timer);
  }, [text, speed]);

  const finished = shown.length >= text.length;

  return (
    <span
      className={finished ? '' : 'blink-cursor'}
      style={{
        whiteSpace: 'pre-wrap',
      }}
    >
      {shown}
    </span>
  );
}

export default function AgentPanel({
  analysis,
  daily,
  byRegion,
  byProduct,
  lookbackDays,
}) {
  const [log, setLog] = useState([
    {
      id: crypto.randomUUID(),
      role: 'agent',
      text:
        'Xin chào, tôi là Agent An — trợ lý phân tích dữ liệu bán hàng. Bạn có thể hỏi tôi bất kỳ câu hỏi nào về dữ liệu hiện tại.',
    },
  ]);

  const [input, setInput] = useState('');
  const [thinking, setThinking] = useState(false);

  const [reportOpen, setReportOpen] = useState(false);
  const [report, setReport] = useState('');

  const scrollRef = useRef(null);

  useEffect(() => {
    if (!scrollRef.current) return;

    scrollRef.current.scrollTop =
      scrollRef.current.scrollHeight;
  }, [log, thinking]);

  function pushMessage(role, text) {
    setLog((current) => [
      ...current,
      {
        id: crypto.randomUUID(),
        role,
        text,
      },
    ]);
  }

  async function sendQuestion(question) {
    const cleanQuestion = question.trim();

    if (!cleanQuestion || thinking) {
      return;
    }

    pushMessage('user', cleanQuestion);

    setThinking(true);

    try {
      const result = await askAgent({
        question: cleanQuestion,

        lookbackDays,

        daily,
        byRegion,
        byProduct,

        analysis,

        history: log,
      });

      pushMessage(
        'agent',
        result.answer ||
        'Tôi chưa nhận được câu trả lời từ Agent Service.'
      );
    } catch (error) {
      pushMessage(
        'agent',
        error instanceof Error
          ? `Không thể xử lý câu hỏi: ${error.message}`
          : 'Không thể kết nối với Agent Service.'
      );
    } finally {
      setThinking(false);
    }
  }

  async function handleSend() {
    const text = input.trim();

    if (!text) {
      return;
    }

    setInput('');

    await sendQuestion(text);
  }

  async function handleQuickAction(action) {
    await sendQuestion(action.question);
  }

  function handleGenerateReport() {
    try {
      setThinking(true);

      const full = buildFullReport(analysis);

      setReport(full);
      setReportOpen(true);

      pushMessage(
        'agent',
        'Đã tạo xong báo cáo tổng hợp từ dữ liệu dashboard hiện tại.'
      );
    } catch (error) {
      pushMessage(
        'agent',
        error instanceof Error
          ? `Không thể tạo báo cáo: ${error.message}`
          : 'Không thể tạo báo cáo.'
      );
    } finally {
      setThinking(false);
    }
  }

  function downloadReport() {
    const blob = new Blob(
      [report],
      {
        type: 'text/markdown;charset=utf-8',
      }
    );

    const url = URL.createObjectURL(blob);

    const a = document.createElement('a');

    a.href = url;

    a.download =
      `bao-cao-ban-hang-${new Date()
        .toISOString()
        .slice(0, 10)}.md`;

    document.body.appendChild(a);

    a.click();

    a.remove();

    URL.revokeObjectURL(url);
  }

  return (
    <div
      style={{
        background: 'var(--bg-panel)',
        border: '1px solid var(--border)',
        borderRadius: 'var(--radius-md)',
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        minHeight: 0,
        overflow: 'hidden',
        position: 'relative',
      }}
    >
      {/* HEADER */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          padding: '14px 16px',
          borderBottom: '1px solid var(--border)',
          background: 'var(--bg-panel-alt)',
        }}
      >
        <div
          style={{
            width: 26,
            height: 26,
            borderRadius: 7,
            background: 'rgba(63,167,150,0.15)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <Sparkles
            size={14}
            color="var(--accent-teal)"
          />
        </div>

        <div>
          <div
            style={{
              fontFamily: 'var(--font-display)',
              fontSize: 13.5,
              fontWeight: 600,
            }}
          >
            Agent An
          </div>

          <div
            style={{
              fontSize: 11,
              color: 'var(--text-muted)',
            }}
          >
            Gemini AI · Phân tích dữ liệu bán hàng
          </div>
        </div>

        <div
          style={{
            marginLeft: 'auto',
            display: 'flex',
            alignItems: 'center',
            gap: 6,
          }}
        >
          <span
            style={{
              width: 6,
              height: 6,
              borderRadius: '50%',
              background: thinking
                ? 'var(--accent-gold)'
                : 'var(--accent-teal)',
            }}
          />

          <span
            className="mono"
            style={{
              fontSize: 10.5,
              color: 'var(--text-muted)',
            }}
          >
            {thinking
              ? 'đang phân tích'
              : 'sẵn sàng'}
          </span>
        </div>
      </div>

      {/* CONTEXT */}
      <div
        style={{
          padding: '8px 16px',
          borderBottom: '1px solid var(--border-soft)',
          color: 'var(--text-muted)',
          fontSize: 11,
        }}
      >
        Agent đang phân tích dữ liệu trong{' '}
        <span
          className="mono"
          style={{
            color: 'var(--accent-gold)',
          }}
        >
          {lookbackDays} ngày
        </span>
        .
      </div>

      {/* CHAT */}
      <div
        ref={scrollRef}
        className="mono"
        style={{
          flex: 1,
          minHeight: 0,
          overflowY: 'auto',
          padding: '14px 16px',
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
          fontSize: 12.5,
          lineHeight: 1.6,
        }}
      >
        {log.map((entry) => (
          <div
            key={entry.id}
            className="fade-up"
            style={{
              display: 'flex',
              gap: 8,
              alignItems: 'flex-start',
            }}
          >
            <span
              style={{
                flexShrink: 0,
                color:
                  entry.role === 'agent'
                    ? 'var(--accent-teal)'
                    : 'var(--text-muted)',
                fontWeight: 600,
              }}
            >
              {entry.role === 'agent'
                ? '›'
                : '$'}
            </span>

            <span
              style={{
                color:
                  entry.role === 'agent'
                    ? 'var(--text-secondary)'
                    : 'var(--text-primary)',
              }}
            >
              {entry.role === 'agent' ? (
                <TypedLine text={entry.text} />
              ) : (
                entry.text
              )}
            </span>
          </div>
        ))}

        {thinking && (
          <div
            style={{
              display: 'flex',
              gap: 8,
              color: 'var(--text-muted)',
            }}
          >
            <span
              style={{
                color: 'var(--accent-teal)',
                fontWeight: 600,
              }}
            >
              ›
            </span>

            <span className="blink-cursor">
              Gemini đang phân tích dữ liệu...
            </span>
          </div>
        )}
      </div>

      {/* QUICK ACTIONS */}
      <div
        style={{
          padding: '10px 16px',
          borderTop: '1px solid var(--border)',
          display: 'flex',
          flexWrap: 'wrap',
          gap: 6,
        }}
      >
        {QUICK_ACTIONS.map((action) => (
          <button
            key={action.key}
            onClick={() =>
              handleQuickAction(action)
            }
            disabled={thinking}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '6px 10px',
              borderRadius: 999,
              border: '1px solid var(--border)',
              background: 'var(--bg-panel-alt)',
              color: 'var(--text-secondary)',
              fontSize: 11.5,
              cursor: thinking
                ? 'default'
                : 'pointer',
              opacity: thinking ? 0.5 : 1,
            }}
          >
            <action.icon size={12} />

            {action.label}
          </button>
        ))}

        <button
          onClick={handleGenerateReport}
          disabled={thinking}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 6,
            padding: '6px 10px',
            borderRadius: 999,
            border:
              '1px solid var(--accent-gold-dim)',
            background:
              'rgba(212,167,61,0.1)',
            color: 'var(--accent-gold)',
            fontSize: 11.5,
            cursor: thinking
              ? 'default'
              : 'pointer',
            opacity: thinking ? 0.5 : 1,
          }}
        >
          <FileText size={12} />

          Tạo báo cáo tổng hợp
        </button>
      </div>

      {/* INPUT */}
      <div
        style={{
          padding: '12px 16px',
          borderTop: '1px solid var(--border)',
          display: 'flex',
          gap: 8,
        }}
      >
        <input
          value={input}
          onChange={(event) =>
            setInput(event.target.value)
          }
          onKeyDown={(event) => {
            if (
              event.key === 'Enter' &&
              !event.shiftKey
            ) {
              event.preventDefault();
              handleSend();
            }
          }}
          disabled={thinking}
          placeholder="Hỏi Agent, ví dụ: Vì sao doanh thu giảm?"
          style={{
            flex: 1,
            background: 'var(--bg-panel-alt)',
            border: '1px solid var(--border)',
            borderRadius: 8,
            padding: '9px 12px',
            color: 'var(--text-primary)',
            fontSize: 12.5,
            outline: 'none',
          }}
        />

        <button
          onClick={handleSend}
          disabled={thinking || !input.trim()}
          style={{
            background: 'var(--accent-teal)',
            border: 'none',
            borderRadius: 8,
            width: 36,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            cursor:
              thinking || !input.trim()
                ? 'default'
                : 'pointer',
            color: '#0d211d',
            opacity:
              thinking || !input.trim()
                ? 0.5
                : 1,
          }}
          aria-label="Gửi câu hỏi"
        >
          <Send size={15} />
        </button>
      </div>

      {/* REPORT */}
      {reportOpen && (
        <div
          style={{
            position: 'absolute',
            inset: 0,
            background: 'rgba(10,12,15,0.65)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 20,
            padding: 24,
          }}
          onClick={() =>
            setReportOpen(false)
          }
        >
          <div
            onClick={(event) =>
              event.stopPropagation()
            }
            style={{
              background: 'var(--bg-panel)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-lg)',
              width: 'min(640px, 100%)',
              maxHeight: '80vh',
              display: 'flex',
              flexDirection: 'column',
              overflow: 'hidden',
            }}
          >
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                padding: '14px 18px',
                borderBottom:
                  '1px solid var(--border)',
                background:
                  'var(--bg-panel-alt)',
              }}
            >
              <FileText
                size={16}
                color="var(--accent-gold)"
              />

              <span
                style={{
                  marginLeft: 8,
                  fontFamily:
                    'var(--font-display)',
                  fontWeight: 600,
                  fontSize: 14,
                }}
              >
                Báo cáo phân tích bán hàng
              </span>

              <button
                onClick={downloadReport}
                style={{
                  marginLeft: 'auto',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  background:
                    'var(--accent-gold)',
                  color: '#231b06',
                  border: 'none',
                  borderRadius: 6,
                  padding: '6px 10px',
                  fontSize: 12,
                  fontWeight: 500,
                  cursor: 'pointer',
                }}
              >
                <Download size={13} />

                Tải .md
              </button>

              <button
                onClick={() =>
                  setReportOpen(false)
                }
                style={{
                  marginLeft: 8,
                  background: 'transparent',
                  border: 'none',
                  color: 'var(--text-muted)',
                  cursor: 'pointer',
                  padding: 4,
                }}
                aria-label="Đóng"
              >
                <X size={16} />
              </button>
            </div>

            <pre
              className="mono"
              style={{
                margin: 0,
                padding: '18px 20px',
                overflowY: 'auto',
                fontSize: 12.5,
                lineHeight: 1.7,
                color: 'var(--text-secondary)',
                whiteSpace: 'pre-wrap',
              }}
            >
              {report}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}