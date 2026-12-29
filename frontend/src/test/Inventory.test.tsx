import { screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import Inventory from '../pages/Inventory'
import type { InventoryPage } from '../types'
import { META, renderWithProviders } from './helpers'

vi.mock('../api/client', async () => {
  const actual = await vi.importActual<typeof import('../api/client')>('../api/client')
  return { ...actual, api: { meta: vi.fn(), summary: vi.fn(), inventory: vi.fn(), ask: vi.fn(), downloadCsv: vi.fn() } }
})

const PAGE: InventoryPage = {
  total: 2,
  limit: 25,
  offset: 0,
  status_counts: { STOCKOUT_RISK: 1, REORDER_SOON: 0, INSUFFICIENT_DATA: 0, OK: 1 },
  rule_description: 'Simple planning rules, not a forecast.',
  items: [
    {
      sku: 'GRO-001', product: 'Rice 5kg', category: 'Grocery', branch: 'Downtown', stock_on_hand: 3,
      avg_daily_units: 1, lead_time_days: 5, safety_stock_units: 2, reorder_point: 7, days_of_cover: 3,
      status: 'STOCKOUT_RISK', reason: 'Stock 3 <= lead-time demand 5.0 (1.00/day x 5 days).',
    },
    {
      sku: 'BEV-001', product: 'Cola', category: 'Beverages', branch: 'Central', stock_on_hand: 90,
      avg_daily_units: 1, lead_time_days: 3, safety_stock_units: 2, reorder_point: 5, days_of_cover: 90,
      status: 'OK', reason: 'Stock 90 > reorder point 5.',
    },
  ],
}

describe('Inventory', () => {
  beforeEach(() => {
    vi.mocked(api.meta).mockResolvedValue(META)
    vi.mocked(api.inventory).mockReset()
  })

  it('shows status labels and the reason for each row', async () => {
    vi.mocked(api.inventory).mockResolvedValue(PAGE)
    renderWithProviders(<Inventory />)
    const table = await screen.findByRole('table')
    expect(within(table).getByText('Stockout risk')).toBeInTheDocument()
    expect(within(table).getByText('OK')).toBeInTheDocument()
    expect(within(table).getByText(/lead-time demand 5\.0/)).toBeInTheDocument()
  })

  it('shows an empty state when no rows match', async () => {
    vi.mocked(api.inventory).mockResolvedValue({ ...PAGE, total: 0, items: [] })
    renderWithProviders(<Inventory />)
    expect(await screen.findByText('No stock lines match these filters.')).toBeInTheDocument()
  })
})
