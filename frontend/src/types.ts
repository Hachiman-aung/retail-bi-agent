export interface Branch { id: number; name: string; city: string }

export interface Meta {
  app_env: string
  llm_provider: string
  inventory_window_days: number
  branches: Branch[]
  categories: string[]
  data_start: string | null
  data_end: string | null
  refreshed_at: string | null
  data_source: string
}

export interface Filters {
  start_date: string
  end_date: string
  branch_id: number | null
  category: string | null
}

export interface Kpis {
  revenue: number
  orders: number
  units: number
  gross_profit: number | null
  products_at_risk: number
}

export interface TrendPoint { period: string; revenue: number; orders: number; units: number }
export interface TopProduct { sku: string; product: string; category: string; units: number; revenue: number }
export interface BranchRow { branch_id: number; branch: string; city: string; revenue: number; orders: number; units: number; gross_profit: number | null }

export interface DashboardSummary {
  period: { start_date: string; end_date: string }
  kpis: Kpis
  revenue_trend: TrendPoint[]
  top_products: TopProduct[]
  branch_revenue: BranchRow[]
}

export type InventoryStatus = 'OK' | 'REORDER_SOON' | 'STOCKOUT_RISK' | 'INSUFFICIENT_DATA'

export interface InventoryItem {
  sku: string
  product: string
  category: string
  branch: string
  stock_on_hand: number
  avg_daily_units: number
  lead_time_days: number
  safety_stock_units: number
  reorder_point: number
  days_of_cover: number | null
  status: InventoryStatus
  reason: string
}

export interface InventoryPage {
  total: number
  limit: number
  offset: number
  status_counts: Record<InventoryStatus, number>
  rule_description: string
  items: InventoryItem[]
}

export interface AskResponse {
  answer: string
  explanation_source: 'ai' | 'template'
  tool_used: string | null
  result: Record<string, unknown>[]
  period: { start_date: string; end_date: string } | null
  applied_filters: Record<string, unknown>
  caveats: string[]
  request_id: string | null
}
