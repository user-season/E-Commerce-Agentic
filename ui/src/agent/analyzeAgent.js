// "Agent" ở đây là một bộ suy luận dựa trên quy tắc + thống kê, chạy hoàn toàn
// phía client — không cần gọi API ngoài. Nó đọc dữ liệu đã tổng hợp và sinh ra
// các nhận định bằng tiếng Việt, giống một nhà phân tích thật sẽ viết.

function mean(arr) {
  return arr.reduce((a, b) => a + b, 0) / (arr.length || 1);
}
function std(arr) {
  const m = mean(arr);
  return Math.sqrt(mean(arr.map((x) => (x - m) ** 2)));
}
function fmtVND(n) {
  return new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 0 }).format(n) + ' đ';
}
function fmtPct(n) {
  const sign = n > 0 ? '+' : '';
  return `${sign}${n.toFixed(1)}%`;
}

// Hồi quy tuyến tính đơn giản để đo xu hướng tổng thể
function linearTrend(series) {
  const n = series.length;
  const xs = series.map((_, i) => i);
  const ys = series;
  const mx = mean(xs);
  const my = mean(ys);
  const num = xs.reduce((s, x, i) => s + (x - mx) * (ys[i] - my), 0);
  const den = xs.reduce((s, x) => s + (x - mx) ** 2, 0) || 1;
  const slope = num / den;
  const growthOverPeriod = (slope * n) / (my || 1);
  return { slope, growthOverPeriod };
}

function detectAnomalies(daily) {
  const values = daily.map((d) => d.revenue);
  const m = mean(values);
  const s = std(values) || 1;
  return daily
    .map((d) => ({ ...d, z: (d.revenue - m) / s }))
    .filter((d) => Math.abs(d.z) >= 2)
    .sort((a, b) => Math.abs(b.z) - Math.abs(a.z));
}

export function runAnalysis({ daily, byRegion, byProduct }) {
  const totalRevenue = daily.reduce((s, d) => s + d.revenue, 0);
  const totalOrders = daily.reduce((s, d) => s + d.orders, 0);
  const totalProfit = daily.reduce((s, d) => s + d.profit, 0);
  const aov = totalRevenue / (totalOrders || 1);

  const half = Math.floor(daily.length / 2);
  const firstHalfRevenue = mean(daily.slice(0, half).map((d) => d.revenue));
  const secondHalfRevenue = mean(daily.slice(half).map((d) => d.revenue));
  const momGrowth = ((secondHalfRevenue - firstHalfRevenue) / (firstHalfRevenue || 1)) * 100;

  const trend = linearTrend(daily.map((d) => d.revenue));
  const anomalies = detectAnomalies(daily);
  const topRegion = byRegion[0] || { name: 'N/A', revenue: 0, orders: 0 };
  const laggingRegion = byRegion[byRegion.length - 1] || topRegion;
  const topProduct = byProduct[0] || { name: 'N/A', revenue: 0, orders: 0, profit: 0 };

  const weekdayTotals = [0, 0, 0, 0, 0, 0, 0];
  const weekdayCounts = [0, 0, 0, 0, 0, 0, 0];
  daily.forEach((d) => {
    const parsed = new Date(`${d.date}T00:00:00`);
    const wd = Number.isNaN(parsed.getTime()) ? d.dayIndex % 7 : (parsed.getDay() + 6) % 7;
    weekdayTotals[wd] += d.revenue;
    weekdayCounts[wd] += 1;
  });
  const weekdayAvg = weekdayTotals.map((t, i) => t / (weekdayCounts[i] || 1));
  const bestWeekdayIdx = weekdayAvg.indexOf(Math.max(...weekdayAvg));
  const weekdayNames = ['Thứ 2', 'Thứ 3', 'Thứ 4', 'Thứ 5', 'Thứ 6', 'Thứ 7', 'Chủ nhật'];

  return {
    totalRevenue,
    totalOrders,
    totalProfit,
    aov,
    momGrowth,
    trend,
    anomalies,
    topRegion,
    laggingRegion,
    topProduct,
    byRegion,
    byProduct,
    bestWeekday: weekdayNames[bestWeekdayIdx],
    fmtVND,
    fmtPct,
  };
}

// Sinh danh sách insight ngắn — dùng cho khung "hội thoại" của agent
export function buildInsights(a, focus = 'overview') {
  const lines = [];

  if (a.totalOrders === 0) {
    return [
      'Chưa có giao dịch thanh toán thành công trong khoảng thời gian đang xem. Hãy chạy producer/consumer hoặc mở rộng khoảng thời gian để dashboard có dữ liệu thực từ PostgreSQL.',
    ];
  }

  if (focus === 'overview' || focus === 'trend') {
    lines.push(
      `Doanh thu ${a.trend.growthOverPeriod >= 0 ? 'tăng' : 'giảm'} ${fmtPctAbs(
        a.trend.growthOverPeriod * 100
      )} qua toàn kỳ theo dõi, với tốc độ tăng trưởng nửa cuối kỳ so với nửa đầu là ${a.fmtPct(a.momGrowth)}.`
    );
    lines.push(`Ngày trong tuần bán chạy nhất là ${a.bestWeekday}, phù hợp để tập trung khuyến mãi flash-sale.`);
  }

  if (focus === 'overview' || focus === 'region') {
    const gap = (
      ((a.topRegion.revenue - a.laggingRegion.revenue) / (a.laggingRegion.revenue || 1)) *
      100
    ).toFixed(0);
    lines.push(
      `${a.topRegion.name} dẫn đầu doanh thu với ${a.fmtVND(a.topRegion.revenue)}, cao hơn khu vực thấp nhất (${
        a.laggingRegion.name
      }) khoảng ${gap}%. Có thể xem xét phân bổ lại ngân sách marketing.`
    );
  }

  if (focus === 'overview' || focus === 'product') {
    lines.push(
      `${a.topProduct.name} là sản phẩm chủ lực, đóng góp ${a.fmtVND(a.topProduct.revenue)} doanh thu và ${
        a.topProduct.orders
      } đơn hàng.`
    );
  }

  if (focus === 'overview' || focus === 'anomaly') {
    if (a.anomalies.length > 0) {
      const top = a.anomalies[0];
      lines.push(
        `Phát hiện ${a.anomalies.length} ngày có doanh thu bất thường. Đáng chú ý nhất là ${top.date} (lệch ${top.z.toFixed(
          1
        )} độ lệch chuẩn so với trung bình) — nên đối chiếu với lịch khuyến mãi hoặc sự cố vận hành.`
      );
    } else {
      lines.push('Không phát hiện bất thường đáng kể nào trong dữ liệu doanh thu theo ngày.');
    }
  }

  return lines;
}

function fmtPctAbs(n) {
  return `${Math.abs(n).toFixed(1)}%`;
}

// Sinh báo cáo đầy đủ dạng markdown — dùng cho nút "Tạo báo cáo"
export function buildFullReport(a) {
  const today = new Date().toLocaleDateString('vi-VN');
  const anomalyLines =
    a.anomalies.length > 0
      ? a.anomalies
          .slice(0, 5)
          .map((x) => `- ${x.date}: ${a.fmtVND(x.revenue)} (lệch ${x.z.toFixed(1)}σ so với trung bình)`)
          .join('\n')
      : '- Không có bất thường đáng kể.';

  const regionLines = a.byRegion
    .map((r, i) => `${i + 1}. ${r.name} — ${a.fmtVND(r.revenue)} (${r.orders} đơn)`)
    .join('\n');

  const productLines = a.byProduct
    .map((p, i) => `${i + 1}. ${p.name} — ${a.fmtVND(p.revenue)}, lợi nhuận ước tính ${a.fmtVND(p.profit)}`)
    .join('\n');

  return `# Báo cáo phân tích bán hàng
Tạo bởi Agent An · ${today}

## 1. Tổng quan
- Tổng doanh thu: ${a.fmtVND(a.totalRevenue)}
- Tổng số đơn hàng: ${a.totalOrders.toLocaleString('vi-VN')}
- Giá trị đơn hàng trung bình (AOV): ${a.fmtVND(Math.round(a.aov))}
- Lợi nhuận ước tính: ${a.fmtVND(a.totalProfit)}
- Tăng trưởng nửa cuối kỳ so với nửa đầu: ${a.fmtPct(a.momGrowth)}

## 2. Xu hướng
Xu hướng tuyến tính cho thấy doanh thu ${a.trend.growthOverPeriod >= 0 ? 'tăng' : 'giảm'} khoảng ${fmtPctAbs(
    a.trend.growthOverPeriod * 100
  )} trong suốt kỳ theo dõi. Ngày trong tuần có doanh thu trung bình cao nhất là **${a.bestWeekday}**.

## 3. Doanh thu theo khu vực
${regionLines}

## 4. Doanh thu theo sản phẩm
${productLines}

## 5. Bất thường phát hiện được
${anomalyLines}

## 6. Đề xuất hành động
- Ưu tiên ngân sách quảng cáo cho ${a.topRegion.name}, đồng thời chạy thử nghiệm A/B tại ${a.laggingRegion.name} để tìm nguyên nhân doanh thu thấp.
- Đẩy mạnh tồn kho và combo khuyến mãi cho **${a.topProduct.name}** vào ${a.bestWeekday} hàng tuần.
- Rà soát vận hành quanh các mốc bất thường ở mục 5 để xác nhận nguyên nhân (khuyến mãi, đứt hàng, hay lỗi ghi nhận dữ liệu).
`;
}
