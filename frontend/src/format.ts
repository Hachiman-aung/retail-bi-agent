export const fmtMoney = (n: number | null | undefined): string =>
  n === null || n === undefined ? 'n/a' : n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

export const fmtInt = (n: number): string => n.toLocaleString('en-US')

export const humanize = (key: string): string => {
  const s = key.replace(/_/g, ' ')
  return s.charAt(0).toUpperCase() + s.slice(1)
}

export function addDays(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00Z`)
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}

export const STATUS_LABEL: Record<string, string> = {
  STOCKOUT_RISK: 'Stockout risk',
  REORDER_SOON: 'Reorder soon',
  OK: 'OK',
  INSUFFICIENT_DATA: 'Not enough data',
}

export function fmtCell(value: unknown): string {
  if (value === null || value === undefined) return 'n/a'
  if (typeof value === 'number') return Number.isInteger(value) ? fmtInt(value) : fmtMoney(value)
  if (typeof value === 'string' && STATUS_LABEL[value]) return STATUS_LABEL[value]
  return String(value)
}
