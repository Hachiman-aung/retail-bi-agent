import { fireEvent, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError } from '../api/client'
import Assistant from '../pages/Assistant'
import type { AskResponse } from '../types'
import { META, renderWithProviders } from './helpers'

vi.mock('../api/client', async () => {
  const actual = await vi.importActual<typeof import('../api/client')>('../api/client')
  return { ...actual, api: { meta: vi.fn(), summary: vi.fn(), inventory: vi.fn(), ask: vi.fn(), downloadCsv: vi.fn() } }
})

const RESPONSE: AskResponse = {
  answer: 'Top 1 products by revenue: Rice 5kg (115.00).',
  explanation_source: 'template',
  tool_used: 'get_top_products',
  result: [{ rank: 1, sku: 'GRO-001', product: 'Rice 5kg', category: 'Grocery', units: 10, revenue: 115 }],
  period: { start_date: '2026-09-01', end_date: '2026-09-30' },
  applied_filters: {},
  caveats: ['Demo data only (synthetic).'],
  request_id: 'abc123',
}

describe('Assistant', () => {
  beforeEach(() => {
    vi.mocked(api.meta).mockResolvedValue(META)
    vi.mocked(api.ask).mockReset()
  })

  it('sends the question with the selected filters and shows answer, table and caveats', async () => {
    vi.mocked(api.ask).mockResolvedValue(RESPONSE)
    renderWithProviders(<Assistant />)
    const input = await screen.findByLabelText('Your question')
    fireEvent.change(input, { target: { value: 'top products please' } })
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }))

    expect(await screen.findByText(RESPONSE.answer)).toBeInTheDocument()
    expect(api.ask).toHaveBeenCalledWith(
      'top products please',
      expect.objectContaining({ start_date: '2026-09-01', end_date: '2026-09-30' }),
    )
    expect(screen.getByText('Basic summary of the computed numbers', { exact: false })).toBeInTheDocument()
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.getByText('Demo data only (synthetic).')).toBeInTheDocument()
  })

  it('shows a readable error when the assistant is unavailable', async () => {
    vi.mocked(api.ask).mockRejectedValue(new ApiError('assistant_unavailable', 'The AI service is unavailable right now.', 503))
    renderWithProviders(<Assistant />)
    fireEvent.change(await screen.findByLabelText('Your question'), { target: { value: 'top products please' } })
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('The AI service is unavailable right now.')
  })
})
