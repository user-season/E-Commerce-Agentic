/** API money uses non-negative decimals with at most two fractional digits.
 * Reject malformed/unsafe amounts rather than silently rounding or concatenating.
 * Arithmetic is performed in integer hundredths; the UI keeps its number model.
 */
export type MoneyInput = string | number;

export function moneyMinorUnits(value: MoneyInput): number {
  const text = String(value);
  if (!/^\d+(?:\.\d{1,2})?$/.test(text)) throw new Error('Số tiền không hợp lệ.');
  const [whole, fraction = ''] = text.split('.');
  const minor = BigInt(whole) * 100n + BigInt(fraction.padEnd(2, '0'));
  if (minor > BigInt(Number.MAX_SAFE_INTEGER)) throw new Error('Số tiền vượt giới hạn an toàn.');
  return Number(minor);
}

export function normalizeMoney(value: MoneyInput): number {
  return moneyMinorUnits(value) / 100;
}

export function sumMoney(values: MoneyInput[]): number {
  const minor = values.reduce((sum, value) => sum + BigInt(moneyMinorUnits(value)), 0n);
  if (minor > BigInt(Number.MAX_SAFE_INTEGER)) throw new Error('Tổng tiền vượt giới hạn an toàn.');
  return Number(minor) / 100;
}

export function moneyDecimal(value: MoneyInput): string {
  const minor = moneyMinorUnits(value);
  return `${Math.floor(minor / 100)}.${String(minor % 100).padStart(2, '0')}`;
}
