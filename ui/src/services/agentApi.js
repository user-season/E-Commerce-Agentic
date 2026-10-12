import { opsRequestJson } from './opsAuth';

const AGENT_CHAT_ENDPOINT = '/agent/chat';

export async function askAgent({
  question,
  lookbackDays,
  daily = [],
  byRegion = [],
  byProduct = [],
  analysis = {},
  history = [],
}) {
  if (!question?.trim()) {
    throw new Error('Câu hỏi không được để trống.');
  }

  const payload = {
    question: question.trim(),

    lookback_days: Number(lookbackDays),

    data: {
      daily,
      by_region: byRegion,
      by_product: byProduct,
      analysis: {
        totalRevenue: Number(analysis.totalRevenue ?? 0),
        totalOrders: Number(analysis.totalOrders ?? 0),
        totalProfit: Number(analysis.totalProfit ?? 0),
        aov: Number(analysis.aov ?? 0),
        momGrowth: Number(analysis.momGrowth ?? 0),

        topRegion: analysis.topRegion
          ? {
              name: analysis.topRegion.name ?? '',
              revenue: Number(analysis.topRegion.revenue ?? 0),
              orders: Number(analysis.topRegion.orders ?? 0),
            }
          : null,

        laggingRegion: analysis.laggingRegion
          ? {
              name: analysis.laggingRegion.name ?? '',
              revenue: Number(analysis.laggingRegion.revenue ?? 0),
              orders: Number(analysis.laggingRegion.orders ?? 0),
            }
          : null,

        topProduct: analysis.topProduct
          ? {
              name: analysis.topProduct.name ?? '',
              revenue: Number(analysis.topProduct.revenue ?? 0),
              orders: Number(analysis.topProduct.orders ?? 0),
            }
          : null,

        bestWeekday: analysis.bestWeekday ?? '',
      },
    },

    history: history
      .filter(
        (item) =>
          item &&
          (item.role === 'user' || item.role === 'agent') &&
          typeof item.text === 'string'
      )
      .slice(-10)
      .map((item) => ({
        role: item.role,
        text: item.text,
      })),
  };

  return opsRequestJson(AGENT_CHAT_ENDPOINT, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}
