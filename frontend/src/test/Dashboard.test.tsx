import { fireEvent, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError } from '../api/client'
import Dashboard from '../pages/Dashboard'
import type { DashboardSummary } from '../types'
import { META, renderWithProviders } from './helpers'

vi.mock('../api/client', async () => {
  const actual = await vi.importActual<typeof import('../api/client')>('../api/client')
  return { ...actual, api: { meta: vi.fn(), summary: vi.fn(), inventory: vi.fn(), ask: vi.fn(), downloadCsv: vi.fn() } }
})

const SUMMARY: DashboardSummary = {
  period: { start_date: '2026-09-01', end_date: '2026-09-30' },
  kpis: { revenue: 1234.5, orders: 40, units: 120, gross_profit: 400, products_at_risk: 7 },
  revenue_trend: [{ period: '2026-09-01', revenue: 100, orders: 3, units: 9 }],
  top_products: [{ sku: 'GRO-001', product: 'Rice 5kg', category: 'Grocery', units: 10, revenue: 115 }],
  branch_revenue: [{ branch_id: 1, branch: 'Downtown', city: 'Yangon', revenue: 900, orders: 20, units: 60, gross_profit: 300 }],
}

describe('Dashboard', () => {
  beforeEach(() => {
    vi.mocked(api.meta).mockResolvedValue(META)
    vi.mocked(api.summary).mockReset()
  })

  it('shows KPIs from the API', async () => {
    vi.mocked(api.summary).mockResolvedValue(SUMMARY)
    renderWithProviders(<Dashboard />)
    expect(await screen.findByText('1,234.50')).toBeInTheDocument()
    expect(screen.getByText('Products at reorder risk')).toBeInTheDocument()
    expect(screen.getByText('7')).toBeInTheDocument()
  })

  it('shows an error state with the server message', async () => {
    vi.mocked(api.summary).mockRejectedValue(new ApiError('invalid_filters', 'end_date must be on or after start_date', 422))
    renderWithProviders(<Dashboard />)
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Could not load the dashboard.')
    expect(alert).toHaveTextContent('end_date must be on or after start_date')
  })

  it('shows an empty state when nothing matches', async () => {
    vi.mocked(api.summary).mockResolvedValue({ ...SUMMARY, kpis: { ...SUMMARY.kpis, orders: 0, revenue: 0 } })
    renderWithProviders(<Dashboard />)
    expect(await screen.findByText('No sales match these filters.')).toBeInTheDocument()
  })

  it('requests data again with the chosen branch', async () => {
    vi.mocked(api.summary).mockResolvedValue(SUMMARY)
    renderWithProviders(<Dashboard />)
    await screen.findByText('1,234.50')
    fireEvent.change(screen.getByLabelText('Branch'), { target: { value: '2' } })
    await waitFor(() =>
      expect(api.summary).toHaveBeenLastCalledWith(
        expect.objectContaining({ branch_id: 2, start_date: '2026-09-01', end_date: '2026-09-30' }),
      ),
    )
  })
})
